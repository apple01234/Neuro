import asyncio
import json
import logging
import httpx
import socketio
from dotenv import load_dotenv
import os

# .env 파일 로드
load_dotenv()

# 로깅 설정
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class ChzzkAPIHandler:
    def __init__(self):
        self.client_id = os.getenv("CHZZK_CLIENT_ID")
        self.client_secret = os.getenv("CHZZK_CLIENT_SECRET")
        self.redirect_uri = os.getenv("CHZZK_REDIRECT_URI")
        self.channel_id = os.getenv("CHZZK_CHANNEL_ID")
        self.access_token = None
        self.refresh_token = None
        self.sio = socketio.AsyncClient() # AsyncClient 사용
        self._register_socketio_events()
        logging.info("ChzzkAPIHandler 초기화 완료.")

    def _register_socketio_events(self):
        @self.sio.event
        async def connect():
            logging.info("치지직 WebSocket 연결 성공.")

        @self.sio.event
        async def disconnect():
            logging.info("치지직 WebSocket 연결 해제.")

        @self.sio.event
        async def message(data): # 치지직 메시지 이벤트 핸들러
            logging.info(f"WebSocket 메시지 수신: {data}")
            await self.handle_websocket_message(data)

        @self.sio.event
        async def chat(data): # 예시: 'chat' 이벤트 핸들러
            logging.info(f"채팅 메시지 수신: {data}")
            # 실제 채팅 메시지 처리 로직 구현
            await self.handle_websocket_message({"type": "chat", "data": data})

        # TODO: 치지직 API 문서에 따라 다른 이벤트 (도네이션, 구독 등) 핸들러 추가

    async def authenticate(self, auth_code: str = None):
        """
        치지직 API 인증을 수행하고 액세스 토큰을 획득합니다.
        실제 구현에서는 OAuth2.0 흐름에 따라 토큰을 요청해야 합니다.
        """
        logging.info("치지직 API 인증 시도...")
        token_url = "https://nid.naver.com/oauth2.0/token"
        data = {
            "grant_type": "authorization_code",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": auth_code,
            "redirect_uri": self.redirect_uri,
        }

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(token_url, data=data)
                response.raise_for_status()
                token_info = response.json()
                self.access_token = token_info.get("access_token")
                self.refresh_token = token_info.get("refresh_token")
                logging.info("치지직 API 인증 완료.")
                return self.access_token
        except httpx.HTTPStatusError as e:
            logging.error(f"HTTP 오류 발생: {e.response.status_code} - {e.response.text}")
        except httpx.RequestError as e:
            logging.error(f"요청 오류 발생: {e}")
        except Exception as e:
            logging.error(f"인증 중 알 수 없는 오류 발생: {e}")
        return None

    async def connect_websocket(self):
        """
        치지직 WebSocket에 연결하여 실시간 이벤트를 수신합니다.
        """
        if not self.access_token:
            logging.error("액세스 토큰이 없습니다. 먼저 인증을 수행하세요.")
            return

        session_auth_url = "https://openapi.chzzk.naver.com/open/v1/sessions/auth/client"
        headers = {
            "client_id": self.client_id,
            "client_secret": self.client_secret
        }
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(session_auth_url, headers=headers)
                response.raise_for_status()
                session_info = response.json()
                websocket_url = session_info.get("content", {}).get("socketUrl")
                if not websocket_url:
                    logging.error("WebSocket URL을 가져오지 못했습니다.")
                    return

            logging.info(f"치지직 WebSocket 연결 시도: {websocket_url}")
            await self.sio.connect(websocket_url, transports=['websocket'])
            await self.sio.wait() # 연결 유지
        except httpx.HTTPStatusError as e:
            logging.error(f"HTTP 오류 발생 (WebSocket URL 획득): {e.response.status_code} - {e.response.text}")
        except httpx.RequestError as e:
            logging.error(f"요청 오류 발생 (WebSocket URL 획득): {e}")
        except Exception as e:
            logging.error(f"치지직 WebSocket 연결 오류: {e}")

    async def handle_websocket_message(self, data: dict):
        """
        수신된 WebSocket 메시지를 처리합니다.
        """
        try:
            logging.info(f"처리된 메시지 데이터: {data}")
            if data.get("type") == "chat":
                chat_data = data.get("data", {})
                logging.info(f"채팅 메시지: {chat_data.get('nickname')}: {chat_data.get('content')}")
            elif data.get("type") == "donation":
                donation_data = data.get("data", {})
                logging.info(f"도네이션: {donation_data.get('nickname')} - {donation_data.get('amount')}: {donation_data.get('message')}")
        except Exception as e:
            logging.error(f"메시지 처리 중 오류 발생: {e}")

# 사용 예시 (테스트용)
async def main():
    chzzk_handler = ChzzkAPIHandler()

    auth_code = os.getenv("CHZZK_AUTH_CODE")
    if not auth_code or auth_code == "너의_획득한_AUTH_CODE":
        logging.error("CHZZK_AUTH_CODE 환경 변수가 설정되지 않았거나 기본값입니다. .env 파일을 확인하세요.")
        return

    await chzzk_handler.authenticate(auth_code=auth_code)
    await chzzk_handler.connect_websocket()

if __name__ == "__main__":
    asyncio.run(main())
