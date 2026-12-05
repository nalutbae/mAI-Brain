# Security Policy / 보안 정책

## Reporting a vulnerability / 취약점 제보

Please **do not** open a public issue for security problems.
Report them privately through GitHub: **Security → Report a vulnerability** on this repository
(GitHub private vulnerability reporting).

보안 문제는 공개 이슈로 올리지 말고, 저장소의 **Security → Report a vulnerability** 메뉴로 비공개 제보해 주세요.

Please include / 다음 내용을 함께 적어 주세요:

- 영향받는 버전 또는 커밋
- 재현 절차 (요청 예시, 설정)
- 예상되는 영향

We aim to acknowledge reports within 3 business days and to share a fix plan within 14 days.
접수 후 영업일 3일 안에 회신하고, 14일 안에 조치 계획을 공유하는 것을 목표로 합니다.

## Supported versions / 지원 버전

Only the latest release on the `main` branch receives security fixes.
보안 수정은 `main` 브랜치의 최신 릴리스에만 적용됩니다.

## Deployment checklist / 운영 배포 체크리스트

- `JWT_SECRET`을 직접 지정하거나, 자동 생성된 `backend/data/.jwt_secret` 파일을 안전하게 보관하세요.
- 초기 관리자 비밀번호는 첫 로그인 후 바로 변경하세요. `ADMIN_PASSWORD`를 비워 두면 랜덤 값이 백엔드 로그에 한 번 출력됩니다.
- 외부에 공개하는 인스턴스라면 `ALLOW_REGISTRATION=false`를 검토하세요.
- 서비스 챗봇 SDK를 쓰지 않는다면 `PUBLIC_CHAT_ENABLED=false`로 익명 채팅을 막으세요. 익명 채팅은 LLM 비용을 발생시킵니다.
- Qdrant(6333/6334)와 백엔드(8000) 포트를 인터넷에 직접 노출하지 말고, HTTPS 리버스 프록시 뒤에 두세요.
- `CORS_ORIGINS`에는 실제 프론트엔드 origin만 넣으세요.
