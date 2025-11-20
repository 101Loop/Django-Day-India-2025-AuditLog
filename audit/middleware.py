import uuid
from django.utils.deprecation import MiddlewareMixin
from django.conf import settings


class RequestContextMiddleware(MiddlewareMixin):
    def process_request(self, request):
        # Ingress request_id; else generate
        request.request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())

        # Resolve actor once per request (user, service)
        module_path = getattr(settings, "AUDIT_ACTOR_RESOLVER", None)
        if module_path:
            mod_name, func_name = module_path.rsplit(".", 1)
            mod = __import__(mod_name, fromlist=[func_name])
            request.actor = getattr(mod, func_name)(request)
        else:
            request.actor = "anonymous"
