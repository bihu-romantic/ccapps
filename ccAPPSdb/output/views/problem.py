import re

from django.utils.encoding import force_str
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _
from django.db.models import Count

from ccAPPSdb.output.models import Problem
from ccAPPSdb.common.report import (
    GridReport,
    GridFieldText,
    GridFieldNumber,
    GridFieldDateTime,
    GridFieldInteger,
)


def getEntities(request):
    return tuple(
        [
            (i["entity"], format_lazy("{}:{}", _(i["entity"]), i["id__count"]))
            for i in Problem.objects.using(request.database)
            .values("entity")
            .annotate(Count("id"))
            .order_by("entity")
        ]
    )


def getNames(request):
    return tuple(
        [
            (i["name"], format_lazy("{}:{}", _(i["name"]), i["id__count"]))
            for i in Problem.objects.using(request.database)
            .values("name")
            .annotate(Count("id"))
            .order_by("name")
        ]
    )


OUTLIER_RE = re.compile(r"^Outlier detected for (?P<detail>.+)$")
SHORTAGE_RE = re.compile(
    r"^Buffer '(?P<buffer>.+)' has material shortage of (?P<quantity>\S+)$"
)


def translate_description(text):
    """Solver messages are stored in English; show them in the UI language.

    Only the display changes. Filters and links keep using the stored text.
    """
    if not text:
        return text
    match = OUTLIER_RE.match(text)
    if match:
        return force_str(
            _("Outlier detected for %(detail)s") % {"detail": match.group("detail")}
        )
    match = SHORTAGE_RE.match(text)
    if match:
        return force_str(
            _("Buffer '%(buffer)s' has material shortage of %(quantity)s")
            % {"buffer": match.group("buffer"), "quantity": match.group("quantity")}
        )
    return text


def translate_row(row):
    row = dict(row)
    for key in ("entity", "name"):
        if row.get(key):
            row[key] = force_str(_(row[key]))
    if "description" in row:
        row["description"] = translate_description(row["description"])
    return row


class Report(GridReport):
    """
    A list report to show problems.
    """

    template = "output/problem.html"
    title = _("Problem report")
    basequeryset = (
        Problem.objects
    )  # TODO .extra(select={'forecast': "select name from forecast where out_problem.owner like forecast.name || ' - %%'",})
    model = Problem
    permissions = (("view_problem_report", "Can view problem report"),)
    frozenColumns = 0
    editable = False
    multiselect = False
    help_url = "user-interface/plan-analysis/problem-report.html"
    @classmethod
    def data_query(cls, request, *args, fields=None, page=None, **kwargs):
        rows = super(Report, cls).data_query(
            request, *args, fields=fields, page=page, **kwargs
        )
        return [translate_row(row) for row in rows]

    rows = (
        GridFieldInteger("id", title=_("id"), key=True, editable=False, hidden=True),
        GridFieldText(
            "entity", title=_("entity"), editable=False, align="center"
        ),  # TODO choices=getEntities
        GridFieldText(
            "name", title=_("name"), editable=False, align="center"
        ),  # TODO choices=getNames
        GridFieldText(
            "owner", title=_("owner"), editable=False, extra='"formatter":probfmt'
        ),
        GridFieldText("description", title=_("description"), editable=False, width=350),
        GridFieldDateTime("startdate", title=_("start date"), editable=False),
        GridFieldDateTime("enddate", title=_("end date"), editable=False),
    )
