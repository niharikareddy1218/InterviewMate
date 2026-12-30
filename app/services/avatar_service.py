import httpx

from app.core.config import settings


BEYOND_PRESENCE_API_BASE = "https://api.bey.dev"


class AvatarAvailability:
    def __init__(
        self,
        available: bool,
        reason: str,
        fallback_to_text: bool = True,
    ) -> None:
        self.available = available
        self.reason = reason
        self.fallback_to_text = fallback_to_text


class BeyondPresenceService:
    """Use official Beyond Presence REST APIs without exposing credentials."""

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def check_availability(self) -> AvatarAvailability:
        api_key = settings.beyond_presence_api_key
        avatar_id = settings.beyond_presence_avatar_id

        if not api_key:
            return AvatarAvailability(
                available=False,
                reason="Beyond Presence API credentials are not configured.",
            )

        if not avatar_id:
            return AvatarAvailability(
                available=False,
                reason="Beyond Presence avatar integration is not configured.",
            )

        headers = {"x-api-key": api_key}
        try:
            if self._client is None:
                async with httpx.AsyncClient(timeout=15) as client:
                    verified = await client.get(
                        f"{BEYOND_PRESENCE_API_BASE}/v1/auth/verify",
                        headers=headers,
                    )
                    avatar = await client.get(
                        f"{BEYOND_PRESENCE_API_BASE}/v1/avatars/{avatar_id}",
                        headers=headers,
                    )
            else:
                verified = await self._client.get(
                    f"{BEYOND_PRESENCE_API_BASE}/v1/auth/verify",
                    headers=headers,
                )
                avatar = await self._client.get(
                    f"{BEYOND_PRESENCE_API_BASE}/v1/avatars/{avatar_id}",
                    headers=headers,
                )
        except (httpx.TimeoutException, httpx.RequestError):
            return AvatarAvailability(
                available=False,
                reason="Beyond Presence is temporarily unavailable.",
            )
        except Exception:
            return AvatarAvailability(
                available=False,
                reason="Beyond Presence could not be reached.",
            )

        if verified.status_code == 204 and avatar.status_code == 200:
            try:
                payload = avatar.json()
            except ValueError:
                return AvatarAvailability(
                    available=False,
                    reason="Beyond Presence returned an invalid response.",
                )
            if not isinstance(payload, dict):
                return AvatarAvailability(
                    available=False,
                    reason="Beyond Presence returned an invalid response.",
                )
            if payload.get("status") == "available":
                return AvatarAvailability(
                    available=True,
                    reason="Beyond Presence avatar is available.",
                    fallback_to_text=False,
                )
            return AvatarAvailability(
                available=False,
                reason="The configured avatar is not available.",
            )

        if verified.status_code in {402, 429} or avatar.status_code in {402, 429}:
            return AvatarAvailability(
                available=False,
                reason="Beyond Presence plan or usage limits are unavailable.",
            )

        if verified.status_code == 401 or avatar.status_code == 401:
            return AvatarAvailability(
                available=False,
                reason="Beyond Presence authentication failed.",
            )

        return AvatarAvailability(
            available=False,
            reason="Beyond Presence could not be reached.",
        )

    async def create_livekit_room(
        self,
        agent_id: str,
        user_name: str,
    ) -> dict:
        api_key = settings.beyond_presence_api_key
        if not api_key:
            raise RuntimeError("Beyond Presence API credentials are not configured.")

        headers = {"x-api-key": api_key}
        payload = {
            "agent_id": agent_id,
            "user_name": user_name,
        }

        try:
            if self._client is None:
                async with httpx.AsyncClient(timeout=15) as client:
                    response = await client.post(
                        f"{BEYOND_PRESENCE_API_BASE}/v1/livekit-rooms",
                        headers=headers,
                        json=payload,
                    )
            else:
                response = await self._client.post(
                    f"{BEYOND_PRESENCE_API_BASE}/v1/livekit-rooms",
                    headers=headers,
                    json=payload,
                )
        except (httpx.TimeoutException, httpx.RequestError) as exc:
            raise RuntimeError(
                "Beyond Presence is temporarily unavailable."
            ) from exc
        except Exception as exc:
            raise RuntimeError(
                "Beyond Presence could not be reached."
            ) from exc

        if response.status_code != 201:
            raise RuntimeError(
                f"Beyond Presence live session unavailable ({response.status_code})."
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise RuntimeError(
                "Beyond Presence returned an invalid response."
            ) from exc

        required = ("id", "livekit_url", "livekit_token")
        if not isinstance(data, dict) or any(
            not data.get(field) for field in required
        ):
            raise RuntimeError(
                "Beyond Presence returned incomplete session data."
            )

        return data
