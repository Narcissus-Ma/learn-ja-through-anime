import ReactMarkdown, { defaultUrlTransform } from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { resolveImageUrl } from '@/utils/resolve-image-url';
interface Props {
  children: string;
}
export function MarkdownContent({ children }: Props) {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      urlTransform={(url, key) => {
        const safe = defaultUrlTransform(url);
        return key === 'src' && safe ? (resolveImageUrl(safe) ?? '') : safe;
      }}
    >
      {children}
    </ReactMarkdown>
  );
}
