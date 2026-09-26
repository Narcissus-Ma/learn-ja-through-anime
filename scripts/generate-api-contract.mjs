import { execFileSync } from 'node:child_process';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

import openapiTS, { astToString } from 'openapi-typescript';
import prettier from 'prettier';

const root = fileURLToPath(new URL('../', import.meta.url));
// 直接导出工厂生成的真实 OpenAPI，不要求启动服务，也不访问数据库。
const schema = execFileSync(
  'uv',
  [
    'run',
    '--frozen',
    'python',
    '-c',
    'import json; from app.main import create_app; print(json.dumps(create_app().openapi(), ensure_ascii=False))',
  ],
  { cwd: `${root}/backend`, encoding: 'utf8', maxBuffer: 8 * 1024 * 1024 },
);
const header = '// 由真实后端 OpenAPI 自动生成，请运行 pnpm generate:api，不要手工修改。\n';
const content = await prettier.format(header + astToString(await openapiTS(JSON.parse(schema))), {
  ...(await prettier.resolveConfig(`${root}/src/types/api-contract.ts`)),
  parser: 'typescript',
});
const target = `${root}/src/types/api-contract.ts`;
if (process.argv.includes('--check')) {
  if ((await readFile(target, 'utf8')) !== content) {
    throw new Error('API 契约发生漂移，请运行 pnpm generate:api 并检查调用方');
  }
  console.log('OpenAPI 与 TypeScript 契约一致。');
} else {
  await mkdir(`${root}/src/types`, { recursive: true });
  await writeFile(target, content);
  console.log('已生成 src/types/api-contract.ts');
}
