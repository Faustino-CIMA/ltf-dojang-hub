"""Public license verify. AllowAny. No personal data and no case details."""

from __future__ import annotations

from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .holds import public_verify_payload


class PublicLicenseVerifyView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, license_id: int):
        return Response(public_verify_payload(license_id))
