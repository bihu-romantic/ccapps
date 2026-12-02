from rest_framework.serializers import SerializerMethodField, ValidationError
from rest_framework_bulk.drf3.serializers import BulkListSerializer, BulkSerializerMixin

from ccAPPSdb.common.api.views import (
    ccAPPSListCreateAPIView,
    ccAPPSRetrieveUpdateDestroyAPIView,
)
from . import models
from ccAPPSdb.common.api.serializers import (
    ModelSerializer,
    getAttributeAPIFilterDefinition,
    getAttributeAPIFields,
    getAttributeAPIReadOnlyFields,
)
from ccAPPSdb.common.api.filters import FilterSet

import logging

logger = logging.getLogger(__name__)


class CalendarFilter(FilterSet):
    class Meta:
        model = models.Calendar
        fields = dict(
            {
                "name": ["exact", "in", "contains"],
                "description": ["exact", "in", "contains"],
                "category": ["exact", "in", "contains"],
                "subcategory": ["exact", "in", "contains"],
                "defaultvalue": ["exact", "in", "gt", "gte", "lt", "lte"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.Calendar),
        )
        filter_fields = fields.keys()


class CalendarSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.Calendar
        fields = (
            "name",
            "description",
            "category",
            "subcategory",
            "defaultvalue",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.Calendar)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.Calendar
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "name"
        partial = True


class CalendarAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.Calendar.objects.using(self.request.database).all()

    serializer_class = CalendarSerializer
    filter_class = CalendarFilter


class CalendardetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.Calendar.objects.using(self.request.database).all()

    serializer_class = CalendarSerializer


class CalendarBucketFilter(FilterSet):
    class Meta:
        model = models.CalendarBucket
        fields = dict(
            {
                "id": ["exact", "in", "gt", "gte", "lt", "lte"],
                "calendar": ["exact", "in"],
                "value": ["exact", "in", "gt", "gte", "lt", "lte"],
                "priority": ["exact", "in", "gt", "gte", "lt", "lte"],
                "startdate": ["exact", "in", "gt", "gte", "lt", "lte"],
                "enddate": ["exact", "in", "gt", "gte", "lt", "lte"],
                "monday": ["exact"],
                "tuesday": ["exact"],
                "wednesday": ["exact"],
                "thursday": ["exact"],
                "friday": ["exact"],
                "saturday": ["exact"],
                "sunday": ["exact"],
                "starttime": ["exact", "in", "gt", "gte", "lt", "lte"],
                "endtime": ["exact", "in", "gt", "gte", "lt", "lte"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.CalendarBucket),
        )
        filter_fields = fields.keys()


class CalendarBucketSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.CalendarBucket
        fields = (
            "id",
            "calendar",
            "startdate",
            "enddate",
            "value",
            "priority",
            "monday",
            "tuesday",
            "wednesday",
            "thursday",
            "friday",
            "saturday",
            "sunday",
            "starttime",
            "endtime",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.CalendarBucket)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.CalendarBucket
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "id"
        partial = True


class CalendarBucketAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.CalendarBucket.objects.using(self.request.database).all()

    fields = (
        "id",
        "calendar",
        "startdate",
        "enddate",
        "value",
        "priority",
        "monday",
        "tuesday",
        "wednesday",
        "thursday",
        "friday",
        "saturday",
        "sunday",
        "starttime",
        "endtime",
        "source",
        "lastmodified",
    )
    serializer_class = CalendarBucketSerializer
    filter_class = CalendarBucketFilter


class CalendarBucketdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.CalendarBucket.objects.using(self.request.database).all()

    serializer_class = CalendarBucketSerializer


class LocationFilter(FilterSet):
    class Meta:
        model = models.Location
        fields = dict(
            {
                "name": ["exact", "in", "contains"],
                "owner": ["exact", "in"],
                "description": ["exact", "in", "contains"],
                "category": ["exact", "in", "contains"],
                "subcategory": ["exact", "in", "contains"],
                "available": ["exact", "in", "gt", "gte", "lt", "lte"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.Location),
        )
        filter_fields = fields.keys()


class LocationSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.Location
        fields = (
            "name",
            "owner",
            "description",
            "category",
            "subcategory",
            "available",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.Location)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.Location
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "name"
        partial = True


class LocationAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.Location.objects.using(self.request.database).all()

    serializer_class = LocationSerializer
    filter_class = LocationFilter


class LocationdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.Location.objects.using(self.request.database).all()

    serializer_class = LocationSerializer


class CustomerFilter(FilterSet):
    class Meta:
        model = models.Customer
        fields = dict(
            {
                "name": ["exact", "in", "contains"],
                "owner": ["exact", "in"],
                "description": ["exact", "in", "contains"],
                "category": ["exact", "in", "contains"],
                "subcategory": ["exact", "in", "contains"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.Customer),
        )
        filter_fields = fields.keys()


class CustomerSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.Customer
        fields = (
            "name",
            "owner",
            "description",
            "category",
            "subcategory",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.Customer)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.Customer
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "name"
        partial = True


class CustomerAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.Customer.objects.using(self.request.database).all()

    serializer_class = CustomerSerializer
    filter_class = CustomerFilter


class CustomerdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.Customer.objects.using(self.request.database).all()

    serializer_class = CustomerSerializer


class ItemFilter(FilterSet):
    class Meta:
        model = models.Item
        fields = dict(
            {
                "name": ["exact", "in", "contains"],
                "owner": ["exact", "in"],
                "description": ["exact", "in", "contains"],
                "category": ["exact", "in", "contains"],
                "subcategory": ["exact", "in", "contains"],
                "cost": ["exact", "in", "gt", "gte", "lt", "lte"],
                "volume": ["exact", "in", "gt", "gte", "lt", "lte"],
                "weight": ["exact", "in", "gt", "gte", "lt", "lte"],
                "uom": ["exact", "in", "contains"],
                "periodofcover": ["exact", "in", "gt", "gte", "lt", "lte"],
                "type": ["exact", "in"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.Item),
        )
        filter_fields = fields.keys()


class ItemSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.Item
        fields = (
            "name",
            "owner",
            "description",
            "category",
            "subcategory",
            "cost",
            "volume",
            "weight",
            "periodofcover",
            "uom",
            "type",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.Item)
        read_only_fields = (
            "lastmodified",
            "periodofcover",
        ) + getAttributeAPIReadOnlyFields(models.Item)
        list_serializer_class = BulkListSerializer
        update_lookup_field = "name"
        partial = True


class ItemAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.Item.objects.using(self.request.database).all()

    serializer_class = ItemSerializer
    filter_class = ItemFilter


class ItemdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.Item.objects.using(self.request.database).all()

    serializer_class = ItemSerializer


class SupplierFilter(FilterSet):
    class Meta:
        model = models.Supplier
        fields = dict(
            {
                "name": ["exact", "in", "contains"],
                "owner": ["exact", "in"],
                "description": ["exact", "in", "contains"],
                "category": ["exact", "in", "contains"],
                "subcategory": ["exact", "in", "contains"],
                "available": ["exact", "in", "gt", "gte", "lt", "lte"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.Supplier),
        )
        filter_fields = fields.keys()


class SupplierSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.Supplier
        fields = (
            "name",
            "owner",
            "description",
            "category",
            "subcategory",
            "available",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.Supplier)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.Supplier
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "name"
        partial = True


class SupplierAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.Supplier.objects.using(self.request.database).all()

    serializer_class = SupplierSerializer
    filter_class = SupplierFilter


class SupplierdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.Supplier.objects.using(self.request.database).all()

    serializer_class = SupplierSerializer


class ItemSupplierFilter(FilterSet):
    class Meta:
        model = models.ItemSupplier
        fields = dict(
            {
                "id": ["exact", "in", "gt", "gte", "lt", "lte"],
                "item": ["exact", "in"],
                "location": ["exact", "in"],
                "supplier": ["exact", "in"],
                "leadtime": ["exact", "in", "gt", "gte", "lt", "lte"],
                "sizeminimum": ["exact", "in", "gt", "gte", "lt", "lte"],
                "sizemultiple": ["exact", "in", "gt", "gte", "lt", "lte"],
                "sizemaximum": ["exact", "in", "gt", "gte", "lt", "lte"],
                "batchwindow": ["exact", "in", "gt", "gte", "lt", "lte"],
                "hard_safety_leadtime": ["exact", "in", "gt", "gte", "lt", "lte"],
                "extra_safety_leadtime": ["exact", "in", "gt", "gte", "lt", "lte"],
                "cost": ["exact", "in", "gt", "gte", "lt", "lte"],
                "priority": ["exact", "in", "gt", "gte", "lt", "lte"],
                "effective_start": ["exact", "in", "gt", "gte", "lt", "lte"],
                "effective_end": ["exact", "in", "gt", "gte", "lt", "lte"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.ItemSupplier),
        )
        filter_fields = fields.keys()


class ItemSupplierSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.ItemSupplier
        fields = (
            "id",
            "item",
            "location",
            "supplier",
            "leadtime",
            "sizeminimum",
            "sizemultiple",
            "sizemaximum",
            "batchwindow",
            "cost",
            "priority",
            "hard_safety_leadtime",
            "extra_safety_leadtime",
            "effective_start",
            "effective_end",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.ItemSupplier)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.ItemSupplier
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "id"
        partial = True


class ItemSupplierAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.ItemSupplier.objects.using(self.request.database).all()

    serializer_class = ItemSupplierSerializer
    filter_class = ItemSupplierFilter


class ItemSupplierdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.ItemSupplier.objects.using(self.request.database).all()

    serializer_class = ItemSupplierSerializer


class ItemDistributionFilter(FilterSet):
    class Meta:
        model = models.ItemDistribution
        fields = dict(
            {
                "id": ["exact", "in", "gt", "gte", "lt", "lte"],
                "item": ["exact", "in"],
                "location": ["exact", "in"],
                "origin": ["exact", "in"],
                "leadtime": ["exact", "in", "gt", "gte", "lt", "lte"],
                "sizeminimum": ["exact", "in", "gt", "gte", "lt", "lte"],
                "sizemultiple": ["exact", "in", "gt", "gte", "lt", "lte"],
                "sizemaximum": ["exact", "in", "gt", "gte", "lt", "lte"],
                "batchwindow": ["exact", "in", "gt", "gte", "lt", "lte"],
                "cost": ["exact", "in", "gt", "gte", "lt", "lte"],
                "priority": ["exact", "in", "gt", "gte", "lt", "lte"],
                "effective_start": ["exact", "in", "gt", "gte", "lt", "lte"],
                "effective_end": ["exact", "in", "gt", "gte", "lt", "lte"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.ItemDistribution),
        )
        filter_fields = fields.keys()


class ItemDistributionSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.ItemDistribution
        fields = (
            "id",
            "item",
            "location",
            "origin",
            "leadtime",
            "sizeminimum",
            "sizemultiple",
            "sizemaximum",
            "batchwindow",
            "cost",
            "priority",
            "effective_start",
            "effective_end",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.ItemDistribution)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.ItemDistribution
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "id"
        partial = True


class ItemDistributionAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.ItemDistribution.objects.using(self.request.database).all()

    serializer_class = ItemDistributionSerializer
    filter_class = ItemDistributionFilter


class ItemDistributiondetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.ItemDistribution.objects.using(self.request.database).all()

    serializer_class = ItemDistributionSerializer


class OperationFilter(FilterSet):
    class Meta:
        model = models.Operation
        fields = dict(
            {
                "name": ["exact", "in", "contains"],
                "type": ["exact", "in"],
                "category": ["exact", "in", "contains"],
                "subcategory": ["exact", "in", "contains"],
                "location": ["exact", "in"],
                "item": ["exact", "in"],
                "posttime": ["exact", "in", "gt", "gte", "lt", "lte"],
                "fence": ["exact", "in", "gt", "gte", "lt", "lte"],
                "sizeminimum": ["exact", "in", "gt", "gte", "lt", "lte"],
                "sizemultiple": ["exact", "in", "gt", "gte", "lt", "lte"],
                "sizemaximum": ["exact", "in", "gt", "gte", "lt", "lte"],
                "cost": ["exact", "in", "gt", "gte", "lt", "lte"],
                "batchwindow": ["exact", "in", "gt", "gte", "lt", "lte"],
                "duration": ["exact", "in", "gt", "gte", "lt", "lte"],
                "duration_per": ["exact", "in", "gt", "gte", "lt", "lte"],
                "search": ["exact", "in"],
                "owner": ["exact", "in"],
                "priority": ["exact", "in", "gt", "gte", "lt", "lte"],
                "effective_start": ["exact", "in", "gt", "gte", "lt", "lte"],
                "effective_end": ["exact", "in", "gt", "gte", "lt", "lte"],
                "available": ["exact", "in"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.Operation),
        )
        filter_fields = fields.keys()


class OperationSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.Operation
        fields = (
            "name",
            "type",
            "description",
            "category",
            "subcategory",
            "item",
            "location",
            "fence",
            "batchwindow",
            "posttime",
            "sizeminimum",
            "sizemultiple",
            "sizemaximum",
            "owner",
            "priority",
            "effective_start",
            "effective_end",
            "available",
            "cost",
            "duration",
            "duration_per",
            "search",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.Operation)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.Operation
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "name"
        partial = True


class OperationAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.Operation.objects.using(self.request.database).all()

    serializer_class = OperationSerializer
    filter_class = OperationFilter


class OperationdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.Operation.objects.using(self.request.database).all()

    serializer_class = OperationSerializer


class SubOperationFilter(FilterSet):
    class Meta:
        model = models.SubOperation
        fields = dict(
            {
                "id": ["exact", "in", "gt", "gte", "lt", "lte"],
                "operation": ["exact", "in"],
                "priority": ["exact", "in", "gt", "gte", "lt", "lte"],
                "suboperation": ["exact", "in"],
                "effective_start": ["exact", "in", "gt", "gte", "lt", "lte"],
                "effective_end": ["exact", "in", "gt", "gte", "lt", "lte"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.SubOperation),
        )
        filter_fields = fields.keys()


class SubOperationSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.SubOperation
        fields = (
            "id",
            "operation",
            "priority",
            "suboperation",
            "effective_start",
            "effective_end",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.SubOperation)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.SubOperation
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "id"
        partial = True


class SubOperationAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.SubOperation.objects.using(self.request.database).all()

    serializer_class = SubOperationSerializer
    filter_class = SubOperationFilter


class SubOperationdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.SubOperation.objects.using(self.request.database).all()

    serializer_class = SubOperationSerializer


class OperationDependencyFilter(FilterSet):
    class Meta:
        model = models.OperationDependency
        fields = dict(
            {
                "id": ["exact", "in", "gt", "gte", "lt", "lte"],
                "operation": ["exact", "in"],
                "blockedby": ["exact", "in"],
                "quantity": ["exact", "in", "gt", "gte", "lt", "lte"],
                "safety_leadtime": ["exact", "in", "gt", "gte", "lt", "lte"],
                "hard_safety_leadtime": ["exact", "in", "gt", "gte", "lt", "lte"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.OperationDependency),
        )
        filter_fields = fields.keys()


class OperationDependencySerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.OperationDependency
        fields = (
            "id",
            "operation",
            "blockedby",
            "quantity",
            "safety_leadtime",
            "hard_safety_leadtime",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.OperationDependency)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.OperationDependency
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "id"
        partial = True


class OperationDependencyAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.OperationDependency.objects.using(self.request.database).all()

    serializer_class = OperationDependencySerializer
    filter_class = OperationDependencyFilter


class OperationDependencydetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.OperationDependency.objects.using(self.request.database).all()

    serializer_class = OperationDependencySerializer


class BufferFilter(FilterSet):
    class Meta:
        model = models.Buffer
        fields = dict(
            {
                "id": ["exact", "in", "gt", "gte", "lt", "lte"],
                "category": ["exact", "in", "contains"],
                "subcategory": ["exact", "in", "contains"],
                "type": ["exact", "in"],
                "location": ["exact", "in"],
                "item": ["exact", "in"],
                "batch": ["exact", "contains"],
                "onhand": ["exact", "in", "gt", "gte", "lt", "lte"],
                "minimum": ["exact", "in", "gt", "gte", "lt", "lte"],
                "minimum_calendar": ["exact", "in", "gt", "gte", "lt", "lte"],
                "maximum": ["exact", "in", "gt", "gte", "lt", "lte"],
                "maximum_calendar": ["exact", "in", "gt", "gte", "lt", "lte"],
                "min_interval": ["exact", "in", "gt", "gte", "lt", "lte"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.Buffer),
        )
        filter_fields = fields.keys()


class BufferSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.Buffer
        fields = (
            "id",
            "description",
            "category",
            "subcategory",
            "type",
            "location",
            "item",
            "batch",
            "onhand",
            "minimum",
            "minimum_calendar",
            "maximum",
            "maximum_calendar",
            "min_interval",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.Buffer)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.Buffer
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "id"
        partial = True


class BufferAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.Buffer.objects.using(self.request.database).all()

    serializer_class = BufferSerializer
    filter_class = BufferFilter


class BufferdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.Buffer.objects.using(self.request.database).all()

    serializer_class = BufferSerializer


class SetupMatrixFilter(FilterSet):
    class Meta:
        model = models.SetupMatrix
        fields = dict(
            {
                "name": ["exact", "in", "contains"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.SetupMatrix),
        )
        filter_fields = fields.keys()


class SetupMatrixSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.SetupMatrix
        fields = ("name", "source", "lastmodified") + getAttributeAPIFields(
            models.SetupMatrix
        )
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.SetupMatrix
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "name"
        partial = True


class SetupMatrixAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.SetupMatrix.objects.using(self.request.database).all()

    serializer_class = SetupMatrixSerializer
    filter_class = SetupMatrixFilter


class SetupMatrixdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.SetupMatrix.objects.using(self.request.database).all()

    serializer_class = SetupMatrixSerializer


class SetupRuleFilter(FilterSet):
    class Meta:
        model = models.SetupRule
        fields = dict(
            {
                "id": ["exact", "in", "contains"],
                "setupmatrix": ["exact", "in"],
                "fromsetup": ["exact", "in"],
                "tosetup": ["exact", "in"],
                "priority": ["exact", "in", "gt", "gte", "lt", "lte"],
                "duration": ["exact", "in", "gt", "gte", "lt", "lte"],
                "cost": ["exact", "in", "gt", "gte", "lt", "lte"],
                "resource": ["exact", "in"],
            },
            **getAttributeAPIFilterDefinition(models.SetupRule),
        )
        filter_fields = fields.keys()


class SetupRuleSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.SetupRule
        fields = (
            "id",
            "setupmatrix",
            "fromsetup",
            "tosetup",
            "priority",
            "duration",
            "cost",
            "resource",
        ) + getAttributeAPIFields(models.SetupRule)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.SetupRule
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "setupmatrix"
        partial = True


class SetupRuleAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.SetupRule.objects.using(self.request.database).all()

    serializer_class = SetupRuleSerializer
    filter_class = SetupRuleFilter


class SetupRuledetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.SetupRule.objects.using(self.request.database).all()

    serializer_class = SetupRuleSerializer


class ResourceFilter(FilterSet):
    class Meta:
        model = models.Resource
        fields = dict(
            {
                "name": ["exact", "in", "contains"],
                "description": ["exact", "in", "contains"],
                "category": ["exact", "in", "contains"],
                "subcategory": ["exact", "in", "contains"],
                "type": ["exact", "in"],
                "maximum": ["exact", "in", "gt", "gte", "lt", "lte"],
                "maximum_calendar": ["exact", "in", "gt", "gte", "lt", "lte"],
                "available": ["exact", "in", "gt", "gte", "lt", "lte"],
                "location": ["exact", "in"],
                "owner": ["exact", "in"],
                "cost": ["exact", "in", "gt", "gte", "lt", "lte"],
                "maxearly": ["exact", "in", "gt", "gte", "lt", "lte"],
                "setupmatrix": ["exact", "in"],
                "efficiency": ["exact", "in", "gt", "gte", "lt", "lte"],
                "efficiency_calendar": ["exact", "in"],
                "constrained": ["exact"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.Resource),
        )
        filter_fields = fields.keys()


class ResourceSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.Resource
        fields = (
            "name",
            "description",
            "category",
            "subcategory",
            "type",
            "maximum",
            "maximum_calendar",
            "available",
            "location",
            "owner",
            "cost",
            "maxearly",
            "setupmatrix",
            "setup",
            "efficiency",
            "efficiency_calendar",
            "constrained",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.Resource)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.Resource
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "name"
        partial = True


class ResourceAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.Resource.objects.using(self.request.database).all()

    serializer_class = ResourceSerializer
    filter_class = ResourceFilter


class ResourcedetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.Resource.objects.using(self.request.database).all()

    serializer_class = ResourceSerializer


class SkillFilter(FilterSet):
    class Meta:
        model = models.Skill
        fields = dict(
            {
                "name": ["exact", "in", "contains"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.Skill),
        )
        filter_fields = fields.keys()


class SkillSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.Skill
        fields = ("name", "source", "lastmodified") + getAttributeAPIFields(
            models.Skill
        )
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.Skill
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "name"
        partial = True


class SkillAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.Skill.objects.using(self.request.database).all()

    serializer_class = SkillSerializer
    filter_class = SkillFilter


class SkilldetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.Skill.objects.using(self.request.database).all()

    serializer_class = SkillSerializer


class ResourceSkillFilter(FilterSet):
    class Meta:
        model = models.ResourceSkill
        fields = dict(
            {
                "id": ["exact", "in", "gt", "gte", "lt", "lte"],
                "resource": ["exact", "in"],
                "skill": ["exact", "in"],
                "effective_start": ["exact", "in", "gt", "gte", "lt", "lte"],
                "effective_end": ["exact", "in", "gt", "gte", "lt", "lte"],
                "priority": ["exact", "in", "gt", "gte", "lt", "lte"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.ResourceSkill),
        )
        filter_fields = fields.keys()


class ResourceSkillSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.ResourceSkill
        fields = (
            "id",
            "resource",
            "skill",
            "effective_start",
            "effective_end",
            "priority",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.ResourceSkill)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.ResourceSkill
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "id"
        partial = True


class ResourceSkillAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.ResourceSkill.objects.using(self.request.database).all()

    serializer_class = ResourceSkillSerializer
    filter_class = ResourceSkillFilter


class ResourceSkilldetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.ResourceSkill.objects.using(self.request.database).all()

    serializer_class = ResourceSkillSerializer


class OperationMaterialFilter(FilterSet):
    class Meta:
        model = models.OperationMaterial
        fields = dict(
            {
                "id": ["exact", "in", "gt", "gte", "lt", "lte"],
                "quantity": ["exact", "in", "gt", "gte", "lt", "lte"],
                "quantity_fixed": ["exact", "in", "gt", "gte", "lt", "lte"],
                "transferbatch": ["exact", "in", "gt", "gte", "lt", "lte"],
                "offset": ["exact", "in", "gt", "gte", "lt", "lte"],
                "operation": ["exact", "in"],
                "item": ["exact", "in"],
                "location": ["exact", "in"],
                "type": ["exact", "in"],
                "effective_start": ["exact", "in", "gt", "gte", "lt", "lte"],
                "effective_end": ["exact", "in", "gt", "gte", "lt", "lte"],
                "name": ["exact", "in", "contains"],
                "priority": ["exact", "in", "gt", "gte", "lt", "lte"],
                "search": ["exact", "contains"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.OperationMaterial),
        )
        filter_fields = fields.keys()


class OperationMaterialSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.OperationMaterial
        fields = (
            "id",
            "operation",
            "item",
            "location",
            "quantity",
            "quantity_fixed",
            "transferbatch",
            "offset",
            "type",
            "effective_start",
            "effective_end",
            "name",
            "priority",
            "search",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.OperationMaterial)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.OperationMaterial
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "id"
        partial = True


class OperationMaterialAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.OperationMaterial.objects.using(self.request.database).all()

    serializer_class = OperationMaterialSerializer
    filter_class = OperationMaterialFilter


class OperationMaterialdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.OperationMaterial.objects.using(self.request.database).all()

    serializer_class = OperationMaterialSerializer


class OperationPlanMaterialFilter(FilterSet):
    class Meta:
        model = models.OperationPlanMaterial
        fields = dict(
            {
                "id": ["exact", "in", "gt", "gte", "lt", "lte"],
                "operationplan": ["exact", "in"],
                "item": ["exact", "in", "gt", "gte", "lt", "lte"],
                "location": ["exact", "in", "gt", "gte", "lt", "lte"],
                "quantity": ["exact", "in", "gt", "gte", "lt", "lte"],
                "onhand": ["exact", "in", "gt", "gte", "lt", "lte"],
                "flowdate": ["exact", "in", "gt", "gte", "lt", "lte"],
                "status": ["exact", "in", "gt", "gte", "lt", "lte"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.OperationPlanMaterial),
        )
        filter_fields = fields.keys()


class OperationPlanMaterialSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.OperationPlanMaterial
        fields = (
            "id",
            "operationplan",
            "item",
            "location",
            "quantity",
            "onhand",
            "flowdate",
            "status",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.OperationPlanMaterial)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.OperationPlanMaterial
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "id"
        partial = True


class OperationPlanMaterialAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.OperationPlanMaterial.objects.using(self.request.database).all()

    serializer_class = OperationPlanMaterialSerializer
    filter_class = OperationPlanMaterialFilter


class OperationPlanMaterialdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.OperationPlanMaterial.objects.using(self.request.database).all()

    serializer_class = OperationPlanMaterialSerializer


class OperationResourceFilter(FilterSet):
    class Meta:
        model = models.OperationResource
        fields = dict(
            {
                "id": ["exact", "in", "gt", "gte", "lt", "lte"],
                "operation": ["exact", "in"],
                "resource": ["exact", "in"],
                "skill": ["exact", "in"],
                "quantity": ["exact", "in", "gt", "gte", "lt", "lte"],
                "quantity_fixed": ["exact", "in", "gt", "gte", "lt", "lte"],
                "effective_start": ["exact", "in", "gt", "gte", "lt", "lte"],
                "effective_end": ["exact", "in", "gt", "gte", "lt", "lte"],
                "name": ["exact", "in", "contains"],
                "priority": ["exact", "in", "gt", "gte", "lt", "lte"],
                "search": ["exact", "contains"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.OperationResource),
        )
        filter_fields = fields.keys()


class OperationResourceSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.OperationResource
        fields = (
            "id",
            "operation",
            "resource",
            "skill",
            "quantity",
            "quantity_fixed",
            "effective_start",
            "effective_end",
            "name",
            "priority",
            "setup",
            "search",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.OperationResource)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.OperationResource
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "id"
        partial = True


class OperationResourceAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.OperationResource.objects.using(self.request.database).all()

    serializer_class = OperationResourceSerializer
    filter_class = OperationResourceFilter


class OperationResourcedetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.OperationResource.objects.using(self.request.database).all()

    serializer_class = OperationResourceSerializer


class OperationPlanResourceFilter(FilterSet):
    class Meta:
        model = models.OperationPlanResource
        fields = dict(
            {
                "id": ["exact", "in", "gt", "gte", "lt", "lte"],
                "operationplan": ["exact", "in"],
                "resource": ["exact", "in"],
                "quantity": ["exact", "in", "gt", "gte", "lt", "lte"],
                "status": ["exact", "in", "gt", "gte", "lt", "lte"],
                "setup": ["exact", "in", "gt", "gte", "lt", "lte"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.OperationPlanResource),
        )
        filter_fields = fields.keys()


class OperationPlanResourceSerializer(BulkSerializerMixin, ModelSerializer):
    startdate = SerializerMethodField()
    enddate = SerializerMethodField()

    def get_startdate(self, obj):
        return obj.operationplan.startdate if obj.operationplan else None

    def get_enddate(self, obj):
        return obj.operationplan.enddate if obj.operationplan else None

    class Meta:
        model = models.OperationPlanResource
        fields = (
            "id",
            "operationplan",
            "resource",
            "quantity",
            "startdate",
            "enddate",
            "status",
            "setup",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.OperationPlanResource)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.OperationPlanResource
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "id"
        partial = True


class OperationPlanResourceAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.OperationPlanResource.objects.using(self.request.database).all()

    serializer_class = OperationPlanResourceSerializer
    filter_class = OperationPlanResourceFilter


class OperationPlanResourcedetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.OperationPlanResource.objects.using(self.request.database).all()

    serializer_class = OperationPlanResourceSerializer


class ManufacturingOrderFilter(FilterSet):
    class Meta:
        model = models.ManufacturingOrder
        fields = dict(
            {
                "reference": ["exact", "in", "contains"],
                "status": ["exact", "in"],
                "operation": ["exact", "in"],
                "quantity": ["exact", "in", "gt", "gte", "lt", "lte"],
                "quantity_completed": ["exact", "in", "gt", "gte", "lt", "lte"],
                "startdate": ["exact", "in", "gt", "gte", "lt", "lte"],
                "enddate": ["exact", "in", "gt", "gte", "lt", "lte"],
                "batch": ["exact", "in", "contains"],
                "criticality": ["exact", "in", "gt", "gte", "lt", "lte"],
                "delay": ["exact", "in", "gt", "gte", "lt", "lte"],
                "plan": [],
                "owner": ["exact", "in"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
                "demand": ["exact", "in"],
            },
            **getAttributeAPIFilterDefinition(models.OperationPlan),
        )
        filter_fields = fields.keys()


class ManufacturingOrderSerializer(BulkSerializerMixin, ModelSerializer):
    class OperationPlanResourceNestedSerializer(BulkSerializerMixin, ModelSerializer):
        class Meta:
            model = models.OperationPlanResource
            fields = ("resource", "quantity", "setup")
            list_serializer_class = BulkListSerializer
            partial = True

    class OperationPlanMaterialNestedSerializer(BulkSerializerMixin, ModelSerializer):
        class Meta:
            model = models.OperationPlanMaterial
            fields = ("item", "quantity", "flowdate")
            list_serializer_class = BulkListSerializer
            partial = True

    resources = OperationPlanResourceNestedSerializer(many=True, required=False)
    materials = OperationPlanMaterialNestedSerializer(many=True, required=False)

    def create(self, validated_data):
        # Normal processing
        opplanreslist = validated_data.pop("resources", [])
        opplanmatlist = validated_data.pop("materials", [])
        mo = super().create(validated_data)
        if opplanreslist:
            self._processOperationPlanResource(mo, opplanreslist)
        if opplanmatlist:
            self._processOperationPlanMaterial(mo, opplanmatlist)
        return mo

    def update(self, instance, validated_data):
        # Normal processing
        opplanreslist = validated_data.pop("resources", [])
        opplanmatlist = validated_data.pop("materials", [])
        mo = super().update(instance, validated_data)
        if opplanreslist:
            self._processOperationPlanResource(mo, opplanreslist)
        if opplanmatlist:
            self._processOperationPlanMaterial(mo, opplanmatlist)
        return mo

    def _processOperationPlanResource(self, mo, opplanreslist):
        database = mo._state.db
        # TODO: check if top loop (line just below) is needed
        for opplanres in opplanreslist:
            for rec in opplanreslist:
                if "resource" in rec:
                    try:
                        rec_res = (
                            models.Resource.objects.all()
                            .using(database)
                            .get(name=rec["resource"])
                        )
                        rec_topres = (
                            models.Resource.objects.all()
                            .using(database)
                            .get(lvl=0, lft__lte=rec_res.lft, rght__gte=rec_res.rght)
                        )
                        found = False
                        for opplanres in (
                            mo.resources.all()
                            .using(database)
                            .select_related("resource")
                        ):
                            topres = (
                                models.Resource.objects.all()
                                .using(database)
                                .get(
                                    lvl=0,
                                    lft__lte=opplanres.resource.lft,
                                    rght__gte=opplanres.resource.rght,
                                )
                            )
                            if topres == rec_topres:
                                opplanres.resource = rec_res
                                if "quantity" in rec:
                                    opplanres.quantity = rec["quantity"]
                                opplanres.save(
                                    using=database,
                                    update_fields=["resource", "quantity"],
                                )
                                found = True
                                break
                        if not found:
                            models.OperationPlanResource(
                                operationplan=mo,
                                resource=rec_res,
                                quantity=rec.get("quantity", 1),
                                startdate=mo.startdate,
                                enddate=mo.enddate,
                            ).save(using=database)
                    except Exception as e:
                        logger.error("REST API error saving manufacturing order:", e)

    def _processOperationPlanMaterial(self, mo, opplanmatlist):
        database = mo._state.db

        # prepare a dict from operationmaterial records
        # where key is name and value is list of items

        qs = (
            models.OperationMaterial.objects.all()
            .using(database)
            .filter(operation=mo.operation)
            .filter(name__isnull=False)
            .values("name", "item")
        )
        dict = {}
        for rec in qs:
            if rec["name"] not in dict:
                dict[rec["name"]] = [rec["item"]]
            else:
                dict[rec["name"]].append(rec["item"])

        # iterate over the opplanmatlist records to see if there are alternates
        for rec in opplanmatlist:
            if "item" in rec:
                try:
                    Found = False
                    for opplanmat in mo.materials.all().using(database):
                        # find lists where item is:

                        for k in dict.keys():
                            if (
                                rec["item"].name in dict[k]
                                and opplanmat.item.name in dict[k]
                            ) or rec["item"].name == opplanmat.item.name:
                                opplanmat.item = rec["item"]
                                if "quantity" in rec:
                                    opplanmat.quantity = rec["quantity"]
                                if "flowdate" in rec:
                                    opplanmat.flowdate = rec["flowdate"]
                                opplanmat.save(
                                    using=database,
                                    update_fields=["item", "quantity", "flowdate"],
                                )
                                Found = True
                                break
                        if Found:
                            break

                    if not Found:
                        models.OperationPlanMaterial(
                            operationplan=mo,
                            item=rec["item"],
                            quantity=rec.get("quantity", 1),
                            flowdate=rec.get(
                                "flowdate",
                                (
                                    mo.enddate
                                    if rec.get("quantity", 1) > 0
                                    else mo.startdate
                                ),
                            ),
                        ).save(using=database)
                except Exception as e:
                    logger.error("REST API error saving manufacturing order:", e)

    class Meta:
        model = models.ManufacturingOrder
        fields = (
            "reference",
            "status",
            "operation",
            "quantity",
            "quantity_completed",
            "startdate",
            "enddate",
            "batch",
            "criticality",
            "delay",
            "plan",
            "owner",
            "source",
            "lastmodified",
            "resources",
            "materials",
            "demand",
        ) + getAttributeAPIFields(models.OperationPlan)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.OperationPlan
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "reference"
        partial = True


class ManufacturingOrderAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.ManufacturingOrder.objects.using(self.request.database).all()

    serializer_class = ManufacturingOrderSerializer
    filter_class = ManufacturingOrderFilter


class ManufacturingOrderdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.ManufacturingOrder.objects.using(self.request.database).all()

    serializer_class = ManufacturingOrderSerializer


class WorkOrderFilter(FilterSet):
    class Meta:
        model = models.WorkOrder
        fields = dict(
            {
                "reference": ["exact", "in", "contains"],
                "status": ["exact", "in"],
                "operation": ["exact", "in"],
                "quantity": ["exact", "in", "gt", "gte", "lt", "lte"],
                "quantity_completed": ["exact", "in", "gt", "gte", "lt", "lte"],
                "startdate": ["exact", "in", "gt", "gte", "lt", "lte"],
                "enddate": ["exact", "in", "gt", "gte", "lt", "lte"],
                "batch": ["exact", "in", "contains"],
                "criticality": ["exact", "in", "gt", "gte", "lt", "lte"],
                "delay": ["exact", "in", "gt", "gte", "lt", "lte"],
                "plan": [],
                "owner": ["exact", "in"],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
                "demand": ["exact", "in"],
            },
            **getAttributeAPIFilterDefinition(models.OperationPlan),
        )
        filter_fields = fields.keys()


class WorkOrderSerializer(BulkSerializerMixin, ModelSerializer):
    class OperationPlanResourceNestedSerializer(BulkSerializerMixin, ModelSerializer):
        class Meta:
            model = models.OperationPlanResource
            fields = ("resource", "quantity", "setup")
            list_serializer_class = BulkListSerializer
            partial = True

    class OperationPlanMaterialNestedSerializer(BulkSerializerMixin, ModelSerializer):
        class Meta:
            model = models.OperationPlanMaterial
            fields = ("item", "quantity", "flowdate")
            list_serializer_class = BulkListSerializer
            partial = True

    resources = OperationPlanResourceNestedSerializer(many=True, required=False)
    materials = OperationPlanMaterialNestedSerializer(many=True, required=False)

    def create(self, validated_data):
        # Normal processing
        opplanreslist = validated_data.pop("resources", [])
        opplanmatlist = validated_data.pop("materials", [])
        wo = super().create(validated_data)
        if opplanreslist:
            self._processOperationPlanResource(wo, opplanreslist)
        if opplanmatlist:
            self._processOperationPlanMaterial(wo, opplanmatlist)
        return wo

    def update(self, instance, validated_data):
        # Normal processing
        opplanreslist = validated_data.pop("resources", [])
        opplanmatlist = validated_data.pop("materials", [])
        mo = super().update(instance, validated_data)
        if opplanreslist:
            self._processOperationPlanResource(mo, opplanreslist)
        if opplanmatlist:
            self._processOperationPlanMaterial(mo, opplanmatlist)
        return mo

    def _processOperationPlanResource(self, wo, opplanreslist):
        database = wo._state.db
        # TODO: check if top loop (line just below) is needed
        for opplanres in opplanreslist:
            for rec in opplanreslist:
                if "resource" in rec:
                    try:
                        rec_res = (
                            models.Resource.objects.all()
                            .using(database)
                            .get(name=rec["resource"])
                        )
                        rec_topres = (
                            models.Resource.objects.all()
                            .using(database)
                            .get(lvl=0, lft__lte=rec_res.lft, rght__gte=rec_res.rght)
                        )
                        found = False
                        for opplanres in (
                            wo.resources.all()
                            .using(database)
                            .select_related("resource")
                        ):
                            topres = (
                                models.Resource.objects.all()
                                .using(database)
                                .get(
                                    lvl=0,
                                    lft__lte=opplanres.resource.lft,
                                    rght__gte=opplanres.resource.rght,
                                )
                            )
                            if topres == rec_topres:
                                opplanres.resource = rec_res
                                if "quantity" in rec:
                                    opplanres.quantity = rec["quantity"]
                                opplanres.save(
                                    using=database,
                                    update_fields=["resource", "quantity"],
                                )
                                found = True
                                break
                        if not found:
                            models.OperationPlanResource(
                                operationplan=wo,
                                resource=rec_res,
                                quantity=rec.get("quantity", 1),
                                startdate=wo.startdate,
                                enddate=wo.enddate,
                            ).save(using=database)
                    except Exception as e:
                        logger.error("REST API error saving manufacturing order:", e)

    def _processOperationPlanMaterial(self, wo, opplanmatlist):
        database = wo._state.db

        # prepare a dict from operationmaterial records
        # where key is name and value is list of items

        qs = (
            models.OperationMaterial.objects.all()
            .using(database)
            .filter(operation=wo.operation)
            .filter(name__isnull=False)
            .values("name", "item")
        )
        dict = {}
        for rec in qs:
            if rec["name"] not in dict:
                dict[rec["name"]] = [rec["item"]]
            else:
                dict[rec["name"]].append(rec["item"])

        # iterate over the opplanmatlist records to see if there are alternates
        for rec in opplanmatlist:
            if "item" in rec:
                try:
                    Found = False
                    for opplanmat in wo.materials.all().using(database):
                        # find lists where item is:

                        for k in dict.keys():
                            if (
                                rec["item"].name in dict[k]
                                and opplanmat.item.name in dict[k]
                            ) or rec["item"].name == opplanmat.item.name:
                                opplanmat.item = rec["item"]
                                if "quantity" in rec:
                                    opplanmat.quantity = rec["quantity"]
                                if "flowdate" in rec:
                                    opplanmat.flowdate = rec["flowdate"]
                                opplanmat.save(
                                    using=database,
                                    update_fields=["item", "quantity", "flowdate"],
                                )
                                Found = True
                                break
                        if Found:
                            break

                    if not Found:
                        models.OperationPlanMaterial(
                            operationplan=wo,
                            item=rec["item"],
                            quantity=rec.get("quantity", 1),
                            flowdate=rec.get(
                                "flowdate",
                                (
                                    wo.enddate
                                    if rec.get("quantity", 1) > 0
                                    else wo.startdate
                                ),
                            ),
                        ).save(using=database)
                except Exception as e:
                    logger.error("REST API error saving manufacturing order:", e)

    class Meta:
        model = models.WorkOrder
        fields = (
            "reference",
            "status",
            "operation",
            "quantity",
            "quantity_completed",
            "startdate",
            "enddate",
            "batch",
            "criticality",
            "delay",
            "plan",
            "owner",
            "source",
            "lastmodified",
            "resources",
            "materials",
            "demand",
        ) + getAttributeAPIFields(models.OperationPlan)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.OperationPlan
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "reference"
        partial = True


class WorkOrderAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.WorkOrder.objects.using(self.request.database).all()

    serializer_class = WorkOrderSerializer
    filter_class = WorkOrderFilter


class WorkOrderdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.WorkOrder.objects.using(self.request.database).all()

    serializer_class = ManufacturingOrderSerializer


class DistributionOrderFilter(FilterSet):
    class Meta:
        model = models.DistributionOrder
        fields = dict(
            {
                "status": ["exact", "in"],
                "reference": ["exact", "in", "contains"],
                "item": ["exact", "in"],
                "origin": ["exact", "in"],
                "destination": ["exact", "in"],
                "quantity": ["exact", "in", "gt", "gte", "lt", "lte"],
                "startdate": ["exact", "in", "gt", "gte", "lt", "lte"],
                "enddate": ["exact", "in", "gt", "gte", "lt", "lte"],
                "batch": ["exact", "in", "contains"],
                "criticality": ["exact", "in", "gt", "gte", "lt", "lte"],
                "delay": ["exact", "in", "gt", "gte", "lt", "lte"],
                "plan": [],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.OperationPlan),
        )
        filter_fields = fields.keys()


class DistributionOrderSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.DistributionOrder
        fields = (
            "reference",
            "status",
            "item",
            "origin",
            "destination",
            "quantity",
            "startdate",
            "enddate",
            "batch",
            "criticality",
            "delay",
            "plan",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.OperationPlan)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.OperationPlan
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "reference"
        partial = True


class DistributionOrderAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.DistributionOrder.objects.using(self.request.database).all()

    serializer_class = DistributionOrderSerializer
    filter_class = DistributionOrderFilter


class DistributionOrderdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.DistributionOrder.objects.using(self.request.database).all()

    serializer_class = DistributionOrderSerializer


class PurchaseOrderFilter(FilterSet):
    class Meta:
        model = models.PurchaseOrder
        fields = dict(
            {
                "reference": ["exact", "in", "contains"],
                "status": ["exact", "in"],
                "item": ["exact", "in"],
                "supplier": ["exact", "in"],
                "location": ["exact", "in"],
                "quantity": ["exact", "in", "gt", "gte", "lt", "lte"],
                "startdate": ["exact", "in", "gt", "gte", "lt", "lte"],
                "enddate": ["exact", "in", "gt", "gte", "lt", "lte"],
                "batch": ["exact", "in", "contains"],
                "criticality": ["exact", "in", "gt", "gte", "lt", "lte"],
                "delay": ["exact", "in", "gt", "gte", "lt", "lte"],
                "plan": [],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.OperationPlan),
        )
        filter_fields = fields.keys()


class PurchaseOrderSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.PurchaseOrder
        fields = (
            "reference",
            "status",
            "item",
            "supplier",
            "location",
            "quantity",
            "startdate",
            "enddate",
            "batch",
            "criticality",
            "batch",
            "delay",
            "plan",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.OperationPlan)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.OperationPlan
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "reference"
        partial = True


class PurchaseOrderAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.PurchaseOrder.objects.using(self.request.database).all()

    serializer_class = PurchaseOrderSerializer
    filter_class = PurchaseOrderFilter


class PurchaseOrderdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.PurchaseOrder.objects.using(self.request.database).all()

    serializer_class = PurchaseOrderSerializer


class DeliveryOrderFilter(FilterSet):
    class Meta:
        model = models.DeliveryOrder
        fields = dict(
            {
                "reference": ["exact", "in", "contains"],
                "status": ["exact", "in"],
                "item": ["exact", "in"],
                "demand": ["exact", "in"],
                "location": ["exact", "in"],
                "quantity": ["exact", "in", "gt", "gte", "lt", "lte"],
                "startdate": ["exact", "in", "gt", "gte", "lt", "lte"],
                "enddate": ["exact", "in", "gt", "gte", "lt", "lte"],
                "due": ["exact", "in", "gt", "gte", "lt", "lte"],
                "batch": ["exact", "in", "contains"],
                "delay": ["exact", "in", "gt", "gte", "lt", "lte"],
                "plan": [],
                "source": ["exact", "in"],
                "lastmodified": ["exact", "in", "gt", "gte", "lt", "lte"],
            },
            **getAttributeAPIFilterDefinition(models.OperationPlan),
        )
        filter_fields = fields.keys()


class DeliveryOrderSerializer(BulkSerializerMixin, ModelSerializer):
    class Meta:
        model = models.DeliveryOrder
        fields = (
            "reference",
            "status",
            "demand",
            "item",
            "location",
            "quantity",
            "startdate",
            "enddate",
            "due",
            "batch",
            "delay",
            "plan",
            "source",
            "lastmodified",
        ) + getAttributeAPIFields(models.OperationPlan)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.OperationPlan
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "reference"
        partial = True


class DeliveryOrderAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.DeliveryOrder.objects.using(self.request.database).all()

    serializer_class = DeliveryOrderSerializer
    filter_class = DeliveryOrderFilter


class DeliveryOrderdetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.DeliveryOrder.objects.using(self.request.database).all()

    serializer_class = DeliveryOrderSerializer


class DemandFilter(FilterSet):
    class Meta:
        model = models.Demand
        fields = dict(
            {
                "name": ["exact", "in", "contains"],
                "description": ["exact", "in", "contains"],
                "category": ["exact", "in", "contains"],
                "subcategory": ["exact", "in", "contains"],
                "item": ["exact", "in"],
                "customer": ["exact", "in"],
                "location": ["exact", "in"],
                "due": ["exact", "in", "gt", "gte", "lt", "lte"],
                "status": ["exact", "in"],
                "operation": ["exact", "in"],
                "quantity": ["exact", "in", "gt", "gte", "lt", "lte"],
                "priority": ["exact", "in", "gt", "gte", "lt", "lte"],
                "batch": ["exact", "in", "contains"],
                "delay": ["exact", "in", "gt", "gte", "lt", "lte"],
                "plannedquantity": ["exact", "in", "gt", "gte", "lt", "lte"],
                "deliverydate": ["exact", "in", "gt", "gte", "lt", "lte"],
                "plan": [],
                "minshipment": ["exact", "in", "gt", "gte", "lt", "lte"],
                "maxlateness": ["exact", "in", "gt", "gte", "lt", "lte"],
                "owner": ["exact", "in"],
            },
            **getAttributeAPIFilterDefinition(models.Demand),
        )
        filter_fields = fields.keys()


class DemandSerializer(BulkSerializerMixin, ModelSerializer):
    def validate(self, attrs):
        attrs = super().validate(attrs)
        request = self.context.get("request")
        database = getattr(request, "database", "default")
        name = attrs.get("name")
        existing = isinstance(self.instance, models.Demand) or (
            name and models.Demand.objects.using(database).filter(pk=name).exists()
        )
        # REST upserts remain partial for existing orders. A new order needs
        # all non-null business fields even though the shared view enables
        # partial serializers; otherwise PostgreSQL raises an HTTP 500.
        if not existing:
            missing = {field: "新建订单必须填写此字段。" for field in
                       ("name", "item", "customer", "location", "due", "quantity")
                       if attrs.get(field) is None}
            if missing:
                raise ValidationError(missing)
        return attrs

    class Meta:
        model = models.Demand
        fields = (
            "name",
            "description",
            "category",
            "subcategory",
            "item",
            "customer",
            "location",
            "due",
            "status",
            "operation",
            "quantity",
            "priority",
            "batch",
            "delay",
            "plannedquantity",
            "deliverydate",
            "plan",
            "minshipment",
            "maxlateness",
            "owner",
            "policy",
        ) + getAttributeAPIFields(models.Demand)
        read_only_fields = ("lastmodified",) + getAttributeAPIReadOnlyFields(
            models.Demand
        )
        list_serializer_class = BulkListSerializer
        update_lookup_field = "name"
        partial = True


class DemandAPI(ccAPPSListCreateAPIView):
    def get_queryset(self):
        return models.Demand.objects.using(self.request.database).all()

    serializer_class = DemandSerializer
    filter_class = DemandFilter


class DemanddetailAPI(ccAPPSRetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        return models.Demand.objects.using(self.request.database).all()

    serializer_class = DemandSerializer
