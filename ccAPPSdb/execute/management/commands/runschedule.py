from django.template.loader import render_to_string
from django.utils.translation import gettext_lazy as _

from .runplan import Command as RunplanCommand


class Command(RunplanCommand):
    title = _("排产调度")
    index = 1

    def handle(self, **options):
        options["schedule_only"] = True
        options["env"] = "supply"
        return super().handle(**options)

    @staticmethod
    def getHTML(request, widget=False):
        if not request.user.has_perm("auth.auth.generate_plan"):
            return None
        return render_to_string("commands/runschedule.html", request=request)
