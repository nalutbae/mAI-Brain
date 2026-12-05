# 운영 배포 체크리스트

`docker compose up`만으로도 돌아가지만, 인터넷에 공개하기 전에는 아래 항목을 확인하세요.

## 필수

- [ ] **관리자 비밀번호**: `ADMIN_PASSWORD`를 강한 값으로 지정하거나, 자동 생성된 비밀번호로 로그인한 뒤 바로 바꿉니다.
- [ ] **HTTPS**: 프론트엔드(기본 3000번) 앞에 TLS를 처리하는 리버스 프록시(Caddy, nginx, 클라우드 로드밸런서)를 둡니다. 로그인 쿠키가 평문으로 오가지 않게 합니다.
- [ ] **회원가입**: 내부용이면 `ALLOW_REGISTRATION=false`로 막고 관리자가 계정을 만듭니다.
- [ ] **익명 채팅**: 서비스 챗봇 SDK를 쓰지 않으면 `PUBLIC_CHAT_ENABLED=false`. 익명 채팅은 LLM 비용을 누구나 쓸 수 있다는 뜻입니다.
- [ ] **포트**: Qdrant(6333)와 백엔드(8000)는 기본으로 `127.0.0.1`에만 열립니다. 이 설정을 바꾸지 마세요.
- [ ] **시크릿 백업**: `backend/data/.jwt_secret`, `.widget_secret`이 사라지면 모든 로그인과 위젯 토큰이 무효가 됩니다.

## 권장

- [ ] **CORS**: `CORS_ORIGINS`에는 실제로 백엔드를 직접 부르는 origin만 넣습니다.
- [ ] **업로드 크기**: `MAX_UPLOAD_SIZE_MB`를 문서 규모에 맞게 줄입니다. 리버스 프록시의 요청 크기 제한(`client_max_body_size` 등)도 같이 맞춥니다.
- [ ] **스트리밍 타임아웃**: 프록시의 읽기 타임아웃을 120초 이상으로 두고, 응답 버퍼링을 끕니다(nginx: `proxy_buffering off`). 그렇지 않으면 긴 답변이 중간에 끊깁니다.
- [ ] **이미지 고정**: 운영에서는 `:latest` 대신 릴리스 태그(`ghcr.io/nalutbae/mai-brain-backend:v0.2.0` 등)를 씁니다.
- [ ] **로그**: `docker compose logs`를 수집기로 보내거나 Docker 로그 로테이션을 설정합니다.

## 백업

| 경로 | 내용 | 주기 |
| --- | --- | --- |
| `backend/data/` | 사용자, 세션, 설정, 시크릿, 워크스페이스 | 매일 |
| `data/uploads/` | 원본 문서 | 업로드할 때마다 |
| `data/qdrant_storage/` | 벡터 | 선택 (원본과 설정이 있으면 재인덱싱으로 복구 가능) |

벡터는 다시 만들 수 있으므로 가장 중요한 것은 `backend/data/`와 `data/uploads/`입니다.

## 리버스 프록시 예시 (Caddy)

```caddyfile
chat.example.com {
    reverse_proxy localhost:3000 {
        flush_interval -1
        transport http {
            read_timeout 180s
        }
    }
}
```

## 규모 키우기

- 문서가 수십만 청크를 넘으면 Qdrant를 별도 서버나 Qdrant Cloud로 옮기고 `QDRANT_URL`만 바꿉니다.
- 백엔드를 여러 대 띄울 때는 `JWT_SECRET`, `WIDGET_TOKEN_SECRET`을 환경변수로 같게 지정하세요. 다만 설정·세션 일부가 `backend/data/`의 로컬 파일에 저장되므로, 지금은 백엔드 한 대 운영을 권장합니다.
