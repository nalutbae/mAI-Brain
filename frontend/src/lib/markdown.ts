/**
 * LLM 답변 마크다운 렌더링 설정.
 *
 * 답변에는 인용 뱃지(<sup class="cite-badge">)를 넣기 위해 raw HTML을 허용하지만,
 * 답변은 업로드 문서 내용에 영향을 받으므로 그 밖의 HTML(스크립트, 이벤트 속성,
 * iframe, form 등)은 rehype-sanitize로 제거한다. 코드 하이라이트는 정화 뒤에 적용한다.
 */
import type { PluggableList } from "unified";
import rehypeHighlight from "rehype-highlight";
import rehypeRaw from "rehype-raw";
import rehypeSanitize, { defaultSchema } from "rehype-sanitize";

const schema = {
  ...defaultSchema,
  attributes: {
    ...defaultSchema.attributes,
    sup: [...(defaultSchema.attributes?.sup ?? []), ["className", "cite-badge"], "dataCite", "title"],
    code: [...(defaultSchema.attributes?.code ?? []), ["className", /^language-./]],
  },
};

export const answerRehypePlugins: PluggableList = [rehypeRaw, [rehypeSanitize, schema], rehypeHighlight];

/** 인용 뱃지 title 속성에 넣을 문자열 이스케이프 */
export function escapeAttr(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}
