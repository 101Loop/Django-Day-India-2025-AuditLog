from django.contrib import admin
from .models import Post
from audit.decorators import audited_admin_save


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "is_published", "updated_at")

    def save_model(self, request, obj, form, change):
        # Wrap the normal save with an audited call
        return audited_admin_save(
            request=request,
            instance=obj,
            change=change,
            form=form,
            action="admin.save_post",
            subject_type="Post",
            subject_id=str(obj.pk) if obj.pk else None,
        )
