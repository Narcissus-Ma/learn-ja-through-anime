import { readdir, readFile, lstat } from 'node:fs/promises';
import { resolve, relative, basename } from 'node:path';
import { pathToFileURL } from 'node:url';

// 独立扫描实际产物，不依赖构建器是否正确复制 public 目录。
async function filesUnder(root) {
  const result = [];
  for (const item of await readdir(root, { withFileTypes: true })) {
    const path = resolve(root, item.name);
    if ((await lstat(path)).isSymbolicLink()) throw new Error('构建检查不接受符号链接');
    if (item.isDirectory()) result.push(...(await filesUnder(path)));
    else if (item.isFile()) result.push(path);
  }
  return result;
}

export async function verifyPrivateBuild(output, source) {
  const sourceFiles = source === null ? [] : await filesUnder(source);
  const privateContents = [];
  for (const file of sourceFiles) {
    const content = await readFile(file);
    if (content.length) privateContents.push(content);
    if (file.endsWith('.json')) {
      const collect = (value) => {
        if (typeof value === 'string' && value.length >= 16) {
          privateContents.push(Buffer.from(value), Buffer.from(JSON.stringify(value).slice(1, -1)));
        } else if (value && typeof value === 'object') {
          Object.values(value).forEach(collect);
        }
      };
      collect(JSON.parse(content.toString('utf8')));
    }
    if (file.endsWith('.md')) {
      for (const line of content.toString('utf8').split(/\r?\n/u)) {
        if (line.trim().length >= 32) privateContents.push(Buffer.from(line.trim()));
      }
    }
  }
  const failures = [];
  for (const file of await filesUnder(output)) {
    const name = relative(output, file).replaceAll('\\', '/');
    if (
      /(^|\/)(data|content-legacy|\.local-backups|\.local-data)(\/|$)/u.test(name) ||
      /\.(md|sqlite|sqlite3|db)(?:-|$)/iu.test(basename(file))
    ) {
      failures.push(name);
      continue;
    }
    const content = await readFile(file);
    if (privateContents.some((privateContent) => content.includes(privateContent))) {
      failures.push(name);
    }
  }
  if (failures.length) throw new Error(`构建产物包含私人源内容：${failures.join('、')}`);
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  try {
    const withoutSource = process.argv.includes('--without-source');
    await verifyPrivateBuild(
      resolve(process.argv[2] ?? 'dist'),
      withoutSource ? null : resolve('content-legacy'),
    );
    console.log(
      withoutSource
        ? '静态路径检查通过；容器构建未接收私人源，内容指纹须在主机另行校验。'
        : '静态构建检查通过：未包含迁移源、私人索引或笔记。',
    );
  } catch (error) {
    console.error(error instanceof Error ? error.message : '静态构建检查失败');
    process.exitCode = 1;
  }
}
