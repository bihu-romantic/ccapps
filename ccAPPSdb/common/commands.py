from datetime import datetime
import io
import json
from importlib import import_module
from operator import attrgetter
import os
import sys
import site
import logging
from threading import Thread


def planning_success_status(message):
    """Return the terminal status/message for a completed planner process.

    Local CP can complete technically while rejecting its candidate.  Its
    per-task outcome must survive the generic task finalizer and must be
    reported as Failed when its boolean status is false.
    """
    message = message or ""
    if not message.startswith("local_outcome="):
        return "Done", ""
    try:
        outcome = json.loads(message[len("local_outcome=") :])
    except Exception:
        return "Failed", message
    success = outcome.get("status")
    if not isinstance(success, bool):
        # Compatibility with outcomes persisted before status was unified.
        success = outcome.get("local_ok") is True
    return ("Done" if success else "Failed"), message


def planning_failure_message(message, error):
    """Keep this task's rejected outcome through outer process failures."""
    if message and message.startswith("local_outcome="):
        try:
            outcome = json.loads(message[len("local_outcome=") :])
            outcome["status"] = False
            outcome.setdefault("error", str(error))
            return "local_outcome=" + json.dumps(outcome, ensure_ascii=False)
        except (ValueError, TypeError):
            pass
    return str(error)


if __name__ == "__main__":
    # Autodetect Python virtual enviroment
    venv = os.environ.get("VIRTUAL_ENV", None)
    if not venv:
        try:
            curdir = os.path.dirname(os.path.realpath(__file__))
        except NameError:
            curdir = os.getcwd()
        for candidate in (
            # Development layout
            os.path.join(curdir, "venv"),
            # Linux install layout
            os.path.join(curdir, "..", "share", "ccAPPS", "venv"),
        ):
            if os.path.isfile(
                os.path.join(candidate, "bin", "python3")
            ) and os.path.isfile(os.path.join(candidate, "bin", "activate")):
                os.environ["VIRTUAL_ENV"] = candidate
                venv = candidate
                break

    # Activate Python virtual environment
    if venv:
        prev_length = len(sys.path)
        os.environ["PATH"] = os.pathsep.join(
            [os.path.join(venv, "bin")] + os.environ.get("PATH", "").split(os.pathsep)
        )
        path = os.path.realpath(
            os.path.join(
                venv,
                "lib",
                "python%d.%d" % sys.version_info[:2],
                "site-packages",
            )
        )
        site.addsitedir(path)
        sys.path[:] = sys.path[prev_length:] + sys.path[0:prev_length]
        sys.real_prefix = sys.prefix
        sys.prefix = venv

    # Initialize django
    import django

    django.setup()

from django.conf import settings
from django.db import DEFAULT_DB_ALIAS, connections
from django.utils.encoding import force_str

from ccAPPSdb.execute.models import Task
from ccAPPSdb.common.utils import get_databases

logger = logging.getLogger(__name__)


def close_unrelated_database_connections(database):
    """Release schema-discovery connections before a scenario planner runs."""
    for alias in connections:
        connection = connections[alias]
        if alias != database and not connection.in_atomic_block:
            connection.close()


def clean_value(value):
    """
    A small auxilary function to handle newline characters or backslashes
    in exporting data to PostgreSQL over a COPY command.
    """
    if value is None:
        return "\\N"
    elif "\n" in value or "\\" in value or "\r" in value:
        return value.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r")
    else:
        return value


class CopyFromGenerator(io.TextIOBase):
    """
    File-like object to handle exporting data to PostgreSQL over
    a copy command.

    Inspired on and copied from:
      https://hakibenita.com/fast-load-data-python-postgresql
    """

    def __init__(self, itr):
        self._iter = itr
        self._buff = ""

    def readable(self):
        return True

    def _read1(self, n=None):
        while not self._buff:
            try:
                self._buff = next(self._iter)
            except StopIteration:
                break
        ret = self._buff[:n]
        self._buff = self._buff[len(ret) :]
        return ret

    def read(self, n=None):
        line = []
        if n is None or n < 0:
            while True:
                m = self._read1()
                if not m:
                    break
                line.append(m)
        else:
            while n > 0:
                m = self._read1(n)
                if not m:
                    break
                n -= len(m)
                line.append(m)
        return "".join(line)


class PlanTask:
    """
    Base class for steps in the plan generation process
    """

    # Field to be set on each subclass
    description = ""
    sequence = None
    label = None
    export = False

    # Fields for internal use
    task = None
    thread = "main"
    parent = None
    timestamp = None

    @classmethod
    def getWeight(cls, **kwargs):
        return 1

    @classmethod
    def run(cls, **kwargs):
        logger.warning("Warning: PlanTask doesn't implement the run method")

    @classmethod
    def display(cls, indentlevel=0, **kwargs):
        logger.info(
            "%s%s: %s (weight %s)"
            % (indentlevel * " ", cls.mainstep, cls.description, cls.weight)
        )

    @classmethod
    def _sort(self):
        pass

    @classmethod
    def _find(cls, sequence):
        if cls.sequence == sequence:
            return cls

    @classmethod
    def _remove(self, sequence):
        pass


class PlanTaskSequence(PlanTask):
    """
    Class that runs a sequence of task in sequence.
    """

    export = True

    def __init__(self):
        self.steps = []

    def addTask(self, task):
        self.steps.append(task)
        task.parent = self

    def getWeight(self, export=False, **kwargs):
        total = 0
        for s in self.steps:
            if export:
                s.weight = 1 if s.export else -1
            else:
                s.weight = s.getWeight(**PlanTaskRegistry.getArguments())
            if s.weight is not None and s.weight >= 0:
                total += s.weight
        return total

    def run(self, database=DEFAULT_DB_ALIAS, **kwargs):
        # Collect the list of tasks
        task_weight = self.getWeight(**PlanTaskRegistry.getArguments())
        if not task_weight:
            task_weight = 1

        # Execute all tasks in the list
        try:
            progress = 0
            for step in self.steps:
                if step.weight is None or step.weight <= 0:
                    continue

                # Update status and message
                if self.task:
                    self.task.status = "%d%%" % int(progress * 100.0 / task_weight)
                    # The solver writes its outcome directly to this row.
                    # Later export/progress steps must not overwrite it with
                    # their descriptions or a stale in-memory task object.
                    from django.db.models import Case, When, F, Value, TextField

                    Task.objects.using(database).filter(pk=self.task.pk).update(
                        status=self.task.status,
                        message=Case(
                            When(message__startswith="local_outcome=", then=F("message")),
                            default=Value(str(step.description)),
                            output_field=TextField(),
                        ),
                    )

                # Run the step
                stepstart = datetime.now()
                if step.thread == "main":
                    logger.info(
                        "Start step %s '%s'"
                        % (
                            step.sequence,
                            step.description,
                        )
                    )
                else:
                    logger.info(
                        "Start step %s %s '%s'"
                        % (
                            step.thread,
                            step.step,
                            step.description,
                        )
                    )
                step.timestamp = self.timestamp
                step.run(**PlanTaskRegistry.getArguments())
                logger.info(
                    "Finished '%s' in %s %s"
                    % (
                        step.description,
                        str(datetime.now() - stepstart).split(".")[0],
                        "\n" if self.task else "",
                    )
                )
                progress += step.weight

            # Final task status
            if self.task:
                if self.task.name == "runplan":
                    from ccAPPSdb.execute.management.commands.runplan import (
                        clear_one_shot_local_reschedule,
                    )
                    clear_one_shot_local_reschedule(database, self.task.id)
                # The CP step writes its result directly to the task row, so
                # refresh the stale registry object before finalizing it.
                self.task.refresh_from_db(using=database)
                if not self.task.finished:
                    self.task.finished = datetime.now()
                self.task.status, self.task.message = planning_success_status(
                    self.task.message
                )
                self.task.save(using=database)
        except Exception as e:
            if self.task:
                self.task.refresh_from_db(using=database)
                self.task.finished = datetime.now()
                self.task.status = "Failed"
                self.task.message = planning_failure_message(self.task.message, e)
                self.task.save(using=database)
            raise

    def display(self, indentlevel=0, **kwargs):
        for i in self.steps:
            i.weight = i.getWeight(**kwargs)
            if i.weight is not None and i.weight >= 0:
                i.display(indentlevel=indentlevel, **kwargs)

    def getLabels(self, labellist, **kwargs):
        for t in self.steps:
            if t.label:
                if callable(t.label):
                    lbl = t.label(**kwargs)
                elif len(t.label) > 2:
                    lbl = [t.label[0], force_str(t.label[1]), force_str(t.label[2])]
                else:
                    lbl = [t.label[0], force_str(t.label[1])]
                if lbl:
                    found = False
                    for l in labellist:
                        if l[0] == lbl[0]:
                            l[1] = lbl[1]
                            if len(lbl) > 2:
                                l[2] = lbl[2]
                            found = True
                            break
                    if not found:
                        labellist.append([l for l in lbl])
            m = getattr(t, "getLabels", None)
            if callable(m):
                t.getLabels(labellist, **kwargs)
        return labellist

    def _sort(self):
        self.steps = sorted(self.steps, key=attrgetter("step"))
        for i in self.steps:
            i._sort()

    def _find(self, sequence):
        for i in self.steps:
            res = i._find(sequence)
            if res:
                return res

    def _remove(self, sequence):
        for i in self.steps:
            if i.sequence == sequence:
                self.steps.remove(i)
                return
            i._remove(sequence)


class PlanTaskParallel(PlanTask):
    """
    Class that will execute a number of tasks in parallel groups.
    """

    export = True

    class _PlanTaskThread(Thread):
        def __init__(self, seq, name, **kwargs):
            super().__init__()
            self.seq = seq
            self.name = name
            self.kwargs = kwargs
            self.exception = None

        def run(self):
            try:
                self.seq.run(**self.kwargs)
            except Exception as e:
                self.exception = e
            connections.close_all()

    def __init__(self):
        self.groups = {}

    def addTask(self, task):
        if task.thread not in self.groups:
            self.groups[task.thread] = PlanTaskSequence()
        self.groups[task.thread].addTask(task)

    def getWeight(self, **kwargs):
        longest = -1
        for g in self.groups.values():
            g.weight = g.getWeight(**kwargs)
            if g.weight is not None and g.weight > longest:
                longest = g.weight
        return longest

    def run(self, **kwargs):
        threads = []
        for threadname, g in self.groups.items():
            g.timestamp = self.timestamp
            if g.weight is not None and g.weight >= 0:
                threads.append(
                    self._PlanTaskThread(
                        g, name=threadname, **PlanTaskRegistry.getArguments()
                    )
                )
        for t in threads:
            t.start()
        for t in threads:
            t.join()
            # Catch the exception from the worker thread
            if t.exception:
                logger.error("Exception caught on thread %s" % t.name)
                raise t.exception

    def display(self, indentlevel=0, **kwargs):
        for threadname, g in self.groups.items():
            g.weight = g.getWeight(**kwargs)
            if g.weight is not None and g.weight >= 0:
                logger.info(
                    "%s%s Thread %s (weight %s):"
                    % (indentlevel * " ", self.sequence, threadname, g.weight)
                )
            g.display(indentlevel=indentlevel + 2, **kwargs)

    def getLabels(self, labellist, **kwargs):
        for g in self.groups.values():
            g.getLabels(labellist, **kwargs)

    def _sort(self):
        for g in self.groups.values():
            g._sort()

    def _find(self, sequence):
        for g in self.groups.values():
            res = g._find(sequence)
            if res:
                return res

    def _remove(self, task):
        for g in self.groups.values():
            g._remove(task)


class PlanTaskRegistry:
    reg = PlanTaskSequence()
    arguments = {}

    @classmethod
    def addArguments(cls, **kwargs):
        cls.arguments.update(kwargs)

    @classmethod
    def getArguments(cls):
        return cls.arguments

    @classmethod
    def register(cls, task):
        if not issubclass(task, PlanTask):
            logger.warning("Warning: PlanTaskRegistry only registers PlanTask objects")
        elif task.sequence is None:
            logger.warning("Warning: PlanTask doesn't have a sequence")
        else:
            # Remove a previous task at the same sequence
            cls.reg._remove(task.sequence)

            # Compute the hidden attributes
            if isinstance(task.sequence, tuple):
                task.mainstep = task.sequence[0]
                task.thread = task.sequence[1]
                task.step = task.sequence[2]
            else:
                task.mainstep = task.sequence
                task.step = task.sequence

            # Check presence of existing task at this main step
            existing = None
            for s in cls.reg.steps:
                if s.step == task.mainstep:
                    existing = s
                    break
            if isinstance(existing, PlanTaskParallel):
                # Already existing as parallel group
                existing.addTask(task)
            elif not existing and task.thread == "main":
                # Simple sequential step
                cls.reg.addTask(task)
            else:
                # Create a new parallel group
                prll = PlanTaskParallel()
                prll.description = task.description[0]
                prll.sequence = task.mainstep
                prll.step = task.mainstep
                cls.reg.addTask(prll)
                prll.addTask(task)
                if existing:
                    cls.reg.steps.remove(existing)
                    prll.addTask(existing)

            if isinstance(task.description, tuple):
                task.description = task.description[1]
        return task

    @classmethod
    def getTask(cls, sequence=None):
        return cls.reg._find(sequence)

    @classmethod
    def unregister(cls, task):
        if not issubclass(task, PlanTask):
            logger.warning(
                "Warning: PlanTaskRegistry only unregisters PlanTask objects"
            )
        elif task.sequence is None:
            logger.warning("Warning: PlanTask doesn't have a sequence")
        else:
            # Removing a task from the registry
            cls.reg._remove(task.sequence)

    _discovery_has_run = False

    @classmethod
    def autodiscover(cls):
        if not cls._discovery_has_run:
            for app in reversed(settings.INSTALLED_APPS):
                try:
                    import_module("%s.commands" % app)
                except ImportError as e:
                    # Silently ignore if it's the commands module which isn't found
                    if str(e) not in (
                        "No module named %s.commands" % app,
                        "No module named '%s.commands'" % app,
                    ):
                        raise e
            cls.reg._sort()
            cls._discovery_has_run = True

    @classmethod
    def display(cls, **kwargs):
        cls.autodiscover()
        logger.info("Planning task registry:")
        cls.reg.display(indentlevel=1, **kwargs)

    @classmethod
    def run(cls, cluster=-1, database=DEFAULT_DB_ALIAS, export=False, **kwargs):
        cls.autodiscover()
        if export:
            logger.info("Start export at %s" % datetime.now().strftime("%H:%M:%S"))
        else:
            cls.reg.task = None
            if "CCAPPS_TASKID" in os.environ:
                try:
                    cls.reg.task = (
                        Task.objects.all()
                        .using(database)
                        .get(pk=os.environ["CCAPPS_TASKID"])
                    )
                except Task.DoesNotExist:
                    logger.info("Task identifier not found")
            if cls.reg.task and cls.reg.task.status == "Canceling":
                cls.reg.task.status = "Cancelled"
                cls.reg.task.save(using=database)
                sys.exit(2)
        cls.arguments = {"database": database, "export": export, "cluster": cluster}
        cls.arguments.update(kwargs)
        cls.reg.timestamp = datetime.now().replace(microsecond=0)
        cls.reg.run(**cls.arguments)
        if export:
            logger.info("Finished export at %s" % datetime.now().strftime("%H:%M:%S"))
        else:
            logger.info("Finished planning at %s" % datetime.now().strftime("%H:%M:%S"))

    @classmethod
    def getLabels(cls, **kwargs):
        cls.autodiscover()
        labellist = []
        cls.reg.getLabels(labellist, **kwargs)
        return labellist


if __name__ == "__main__":
    # Import the ccAPPS engine module
    import ccAPPS

    # Select database
    try:
        database = os.environ["CCAPPS_DATABASE"] or DEFAULT_DB_ALIAS
    except Exception:
        database = DEFAULT_DB_ALIAS

    # Planning is launched in a fresh subprocess by runplan.  Unlike Django
    # management commands, this entry point didn't initialize the per-thread
    # database routing context.  Consequently unqualified model managers
    # silently read the default scenario, including plan.solver, even when
    # CCAPPS_DATABASE selected another scenario.  Keep all planning settings
    # and data accesses scoped to the requested scenario.
    from ccAPPSdb.common.middleware import _thread_locals
    setattr(_thread_locals, "database", database)
    close_unrelated_database_connections(database)

    # Use the test database if we are running the test suite
    if "CCAPPS_TEST" in os.environ:
        get_databases()[database]["NAME"] = get_databases()[database]["TEST"]["NAME"]

    # Make sure the debug flag is not set!
    # When it is set, the Django database wrapper collects a list of all sql
    # statements executed and their timings. This consumes plenty of memory
    # and cpu time.
    settings.DEBUG = False

    # Send the output to a logfile
    if "CCAPPS_LOGFILE" in os.environ:
        ccAPPS.settings.logfile = os.path.join(
            settings.CCAPPS_LOGDIR, os.environ["CCAPPS_LOGFILE"]
        )

    # Update the task with my processid
    if "CCAPPS_TASKID" in os.environ:
        try:
            task = (
                Task.objects.all().using(database).get(pk=os.environ["CCAPPS_TASKID"])
            )
            task.processid = os.getpid()
            task.save(update_fields=["processid"], using=database)
        except Task.DoesNotExist:
            task = None
    else:
        task = None

    # Find all planning steps and execute them
    from ccAPPSdb.common.commands import PlanTaskRegistry as register

    newstatus = "Done"
    try:
        register.run(database=database)
    except Exception as e:
        logger.error("Error during planning: %s" % e)
        newstatus = "Failed"
        raise
    finally:
        # Clear the processid
        if task:
            task = Task.objects.all().using(database).filter(pk=task.id).first()
            if task:
                task.processid = None
                if newstatus == "Done":
                    task.status, task.message = planning_success_status(task.message)
                else:
                    task.status = newstatus
                if not task.finished:
                    task.finished = datetime.now()
                task.save(
                    update_fields=["processid", "status", "finished", "message"],
                    using=database,
                )
