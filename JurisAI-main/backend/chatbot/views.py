import logging

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ChatMessage, ChatSession
from .services import legal_advice

logger = logging.getLogger(__name__)


class LegalAdvisorAPIView(APIView):
    """
    POST a legal query, get a grounded answer with citations.

    Body:
        {
            "query": str,
            "jurisdiction"?: str,
            "matter_type"?: str,
            "session_id"?: int   # pass to continue an existing conversation
        }

    Response (success):
        {"answer": str, "citations": [...], "references": [...],
         "provider": str, "session_id": int}

    Response (Gemini failure):
        {"error": str, "provider": "gemini", "session_id": int}
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        query = (request.data.get("query") or "").strip()
        if not query:
            return Response(
                {"error": "Please enter a valid query."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # ---- Resolve / create session ----------------------------------------
        session_id = request.data.get("session_id")
        session = None
        if session_id:
            session = ChatSession.objects.filter(
                id=session_id, user=request.user
            ).first()

        if session is None:
            session = ChatSession.objects.create(
                user=request.user,
                title=query[:60],
            )

        # ---- Load conversation history ----------------------------------------
        prior_messages = list(
            session.messages.values("role", "content").order_by("created_at")
        )
        # Limit to last 20 turns to avoid exceeding token limits
        history = prior_messages[-20:]

        logger.debug(
            "Session %d: %d prior message(s) loaded for context",
            session.id,
            len(history),
        )

        # ---- Call the service (with history for contextual responses) ----------
        result = legal_advice(
            query,
            jurisdiction=request.data.get("jurisdiction"),
            matter_type=request.data.get("matter_type"),
            history=history,
        )

        # ---- Persist the new turn only if the API call was successful ---------
        if "answer" in result and not result.get("error"):
            try:
                ChatMessage.objects.create(
                    session=session, role="user", content=query
                )
                ChatMessage.objects.create(
                    session=session,
                    role="assistant",
                    content=result["answer"],
                    citations=result.get("citations", []),
                )
            except Exception as exc:
                logger.warning("Failed to persist chat turn: %s", exc)

        result["session_id"] = session.id
        return Response(result)


class ChatHistoryAPIView(APIView):
    """List the current user's recent conversations for the history panel."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        sessions = ChatSession.objects.filter(user=request.user)[:20]
        data = [
            {
                "id": s.id,
                "title": s.title,
                "updated_at": s.updated_at,
                "message_count": s.messages.count(),
            }
            for s in sessions
        ]
        return Response(data)


class ChatSessionDetailAPIView(APIView):
    """Return the full message thread for one conversation."""

    permission_classes = [IsAuthenticated]

    def get(self, request, session_id):
        session = ChatSession.objects.filter(
            id=session_id, user=request.user
        ).first()
        if session is None:
            return Response(
                {"error": "Conversation not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        messages = [
            {
                "role": m.role,
                "content": m.content,
                "citations": m.citations,
                "created_at": m.created_at,
            }
            for m in session.messages.all()
        ]
        return Response(
            {"id": session.id, "title": session.title, "messages": messages}
        )

    def delete(self, request, session_id):
        """Delete a conversation session and all its messages."""
        session = ChatSession.objects.filter(
            id=session_id, user=request.user
        ).first()
        if session is None:
            return Response(
                {"error": "Conversation not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        session.delete()
        return Response({"message": "Conversation deleted."})
