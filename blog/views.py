from rest_framework import serializers
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response

from audit.drf import audited_drf
from .models import Post


class PostSerializer(serializers.ModelSerializer):
    class Meta:
        model = Post
        fields = ["id", "title", "body", "is_published", "updated_at"]
        read_only_fields = ["id", "updated_at"]


class PostViewSet(viewsets.ModelViewSet):
    queryset = Post.objects.all().order_by("-id")
    serializer_class = PostSerializer

    # ---- READS (optional logging) ----
    @audited_drf(action="post.list", subject_type="Post", log_reads=True)
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @audited_drf(action="post.retrieve", subject_type="Post", log_reads=True)
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    # ---- WRITES ----
    @audited_drf(action="post.create", subject_type="Post")
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    @audited_drf(action="post.update", subject_type="Post")
    def update(self, request, *args, **kwargs):
        partial = False
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

    @audited_drf(action="post.partial_update", subject_type="Post")
    def partial_update(self, request, *args, **kwargs):
        partial = True
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

    @audited_drf(action="post.destroy", subject_type="Post")
    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        sid = instance.pk
        self.perform_destroy(instance)
        # return id so decorator has a fallback even if instance is gone
        return Response({"id": sid}, status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get"])
    @audited_drf(action="get.publish", subject_type="Post")
    def publish(self, request, pk=None):
        post = self.get_object()
        post.is_published = True
        post.save(update_fields=["is_published"])
        return Response(self.get_serializer(post).data, status=200)
