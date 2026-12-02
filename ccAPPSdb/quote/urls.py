"""Current C++ quoting and document APIs."""

from django.urls import re_path
from .ctp_views import api as ctp_api, documents_api
from .imports import import_api

urlpatterns = [
    re_path(r"^api/quote/import/$", import_api, name="quote_import"),
    re_path(r"^api/quote/documents/$", documents_api, name="quote_documents"),
    re_path(r"^api/quote/ctp/$", ctp_api, name="quote_ctp"),
]
autodiscover = True
