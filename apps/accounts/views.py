"""Views for auth: register, login (JWT), profile. File → apps/accounts/views.py"""

import logging

from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import CustomUser
from .serializers import (
    CustomTokenObtainPairSerializer,
    RegisterSerializer,
    UserSerializer,
)


# ---------------------------------------------------------
# Logging
# ---------------------------------------------------------

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# JWT helper
# ---------------------------------------------------------

def _tokens_for_user(user):
    """Return access + refresh token strings for a user."""

    refresh = RefreshToken.for_user(user)

    # Extra claims
    refresh["username"] = user.username
    refresh["role"] = user.role

    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": UserSerializer(user).data,
    }


# ---------------------------------------------------------
# Register
# ---------------------------------------------------------

class RegisterView(generics.CreateAPIView):
    """
    POST /api/v1/auth/register/

    Create a new user and immediately return JWT tokens.
    """

    queryset = CustomUser.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):

        try:
            # -------------------------------------------------
            # Validate registration data
            # -------------------------------------------------

            logger.info(
                "REGISTRATION REQUEST RECEIVED. Data keys: %s",
                list(request.data.keys())
            )

            serializer = self.get_serializer(data=request.data)

            serializer.is_valid(raise_exception=True)

            logger.info("REGISTRATION SERIALIZER VALIDATION SUCCESSFUL")

            # -------------------------------------------------
            # Create user
            # -------------------------------------------------

            user = serializer.save()

            logger.info(
                "USER CREATED SUCCESSFULLY: username=%s id=%s",
                user.username,
                user.id
            )

            # -------------------------------------------------
            # Generate JWT tokens
            # -------------------------------------------------

            tokens = _tokens_for_user(user)

            logger.info(
                "JWT TOKENS CREATED SUCCESSFULLY FOR: %s",
                user.username
            )

            # -------------------------------------------------
            # Return response
            # -------------------------------------------------

            return Response(
                tokens,
                status=status.HTTP_201_CREATED
            )

        except Exception:
            # -------------------------------------------------
            # IMPORTANT:
            # This prints the complete traceback in Render logs
            # while DEBUG can remain False.
            # -------------------------------------------------

            logger.exception("REGISTRATION FAILED")

            # Re-raise the exception so Django still returns 500
            raise


# ---------------------------------------------------------
# Login
# ---------------------------------------------------------

class LoginView(TokenObtainPairView):
    """
    POST /api/v1/auth/login/

    Return access + refresh JWT tokens.
    """

    serializer_class = CustomTokenObtainPairSerializer
    permission_classes = [AllowAny]


# ---------------------------------------------------------
# Current user / profile
# ---------------------------------------------------------

class MeView(APIView):
    """
    GET /api/v1/auth/me/
        Return current user's profile.

    PUT /api/v1/auth/me/
        Update current user's profile.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):

        return Response(
            UserSerializer(request.user).data
        )

    def put(self, request):

        serializer = UserSerializer(
            request.user,
            data=request.data,
            partial=True
        )

        serializer.is_valid(
            raise_exception=True
        )

        serializer.save()

        return Response(
            serializer.data
        )