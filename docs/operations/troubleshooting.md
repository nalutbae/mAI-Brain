# 문제 해결

먼저 백엔드 로그를 확인하세요.

```bash
docker compose logs --tail 200 backend
```

## 로그인

| 증상 | 원인과 해결 |
| --- | --- |
| 관리자 비밀번호를 모름 | `ADMIN_PASSWORD`를 비워 뒀다면 첫 실행 로그에 생성된 비밀번호가 있습니다: `docker compose logs backend \| grep "초기 관리자"` |
| 비밀번호를 바꿨는데 반영 안 됨 | `ADMIN_PASSWORD`는 관리자 계정이 **없을 때만** 씁니다. 이미 있으면 관리 화면에서 바꾸세요. |
| 재시작하면 로그아웃됨 | `backend/data/.jwt_secret`이 지워지고 있습니다. 볼륨 마운트를 확인하거나 `JWT_SECRET`을 지정하세요. |

## 문서와 인덱싱

| 증상 | 원인과 해결 |
| --- | --- |
| 업로드 시 413 | `MAX_UPLOAD_SIZE_MB` 또는 리버스 프록시의 요청 크기 제한 |
| 상태가 "실패" | 로그에서 `인덱싱 실패`를 검색합니다. 대부분 임베딩 API 키 오류입니다. |
| DOCX/HWP 업로드 실패 | `doc-parsers` extra가 없는 slim 이미지인지 확인 |
| 스캔 PDF에서 내용이 없음 | OCR이 꺼져 있거나(`OCR_PROVIDER=none`) 설치되지 않았습니다. `ocr` extra 또는 tesseract 설치 |
| 임베딩 모델을 바꾼 뒤 검색 오류 | 벡터 차원이 달라졌습니다. 전체 재인덱싱 |

## 답변

| 증상 | 원인과 해결 |
| --- | --- |
| "문서에서 찾을 수 없다"만 반복 | 문서가 인덱싱됐는지, 올바른 워크스페이스를 골랐는지 확인. 질문을 문서의 용어로 바꿔 보거나 쿼리 확장을 `auto`로 |
| 답변이 중간에 끊김 | 프록시 버퍼링·타임아웃. [운영 체크리스트](deployment.md#권장) 참고 |
| 답변이 느림 | 리랭커(CPU에서 bge 리랭커는 느립니다)를 끄거나 GPU 사용. `multi_query`·`hyde` 쿼리 확장은 LLM 호출이 한 번 더 듭니다 |
| 다른 언어로 답함 | `RESPONSE_LANGUAGE` 확인. 커스텀 시스템 프롬프트에 언어 지시가 남아 있지 않은지 확인 |

## 서비스 챗봇

| 증상 | 원인과 해결 |
| --- | --- |
| 다른 사이트에서 CORS 오류 | `CORS_ORIGINS`에 그 사이트 origin 추가 |
| SDK에서 401 | `PUBLIC_CHAT_ENABLED=false`입니다. 위젯 방식을 쓰거나 값을 켭니다 |
| 위젯 토큰 403 | 위젯의 허용 origin에 사이트 주소(프로토콜 포함, 끝 `/` 없이)를 넣었는지 확인 |

## 그래도 안 되면

[GitHub 이슈](https://github.com/nalutbae/mAI-Brain/issues)에 버전, 실행 방법, 로그 일부를 남겨 주세요. API 키 같은 비밀 값은 지우고 올려 주세요.
