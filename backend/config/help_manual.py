"""Authenticated download of the four user-manual PDFs."""

from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.http import FileResponse
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

MANUAL_FILES = {
    "lb": "LTF-Dojang-Hub-Benotzerhandbuch-LB.pdf",
    "en": "LTF-Dojang-Hub-User-Manual-EN.pdf",
    "de": "LTF-Dojang-Hub-Benutzerhandbuch-DE.pdf",
    "fr": "LTF-Dojang-Hub-Manuel-utilisateur-FR.pdf",
}


def manual_directory() -> Path:
    bundled = Path("/app/user_manuals")
    if bundled.is_dir():
        return bundled
    return Path(settings.BASE_DIR).resolve().parent / "docs" / "user-manual"


def manual_path(lang: str) -> Path | None:
    filename = MANUAL_FILES.get(lang)
    if filename is None:
        return None
    return manual_directory() / filename


class HelpManualView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        lang = str(request.query_params.get("lang") or "en").strip().lower()
        if lang not in MANUAL_FILES:
            return Response({"detail": "Choose lb, en, de, or fr."}, status=400)
        path = manual_path(lang)
        if path is None or not path.is_file():
            return Response({"detail": "This manual is not available."}, status=404)
        filename = MANUAL_FILES[lang]
        response = FileResponse(path.open("rb"), as_attachment=True, filename=filename, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
