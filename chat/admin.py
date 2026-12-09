from django.contrib import admin

from .models import Citation, Conversation, GeneratedAsset, Message, PipelineMetric


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    fields = ("role", "status", "language", "content", "feedback", "latency_ms", "timings")
    readonly_fields = fields
    can_delete = False


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "mode", "language", "updated_at")
    list_filter = ("mode", "language")
    search_fields = ("title", "user__email")
    inlines = [MessageInline]


@admin.register(PipelineMetric)
class PipelineMetricAdmin(admin.ModelAdmin):
    list_display = ("created_at", "status", "mode", "language", "total_ms", "first_token_ms", "classifier", "hits", "authenticated")
    list_filter = ("status", "mode", "language", "authenticated")
    readonly_fields = [f.name for f in PipelineMetric._meta.fields]

    @admin.display(description="primer token (ms)")
    def first_token_ms(self, obj):
        return obj.timings.get("first_token_ms")

    @admin.display(description="clasificador")
    def classifier(self, obj):
        return obj.timings.get("classifier", "")


admin.site.register(Citation)
admin.site.register(GeneratedAsset)
admin.site.site_header = "CriterIA · Administración"
admin.site.site_title = "CriterIA"
