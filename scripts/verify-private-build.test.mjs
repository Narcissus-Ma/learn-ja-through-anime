import assert from 'node:assert/strict';
import { mkdtemp, mkdir, writeFile, rm, symlink } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';

import { verifyPrivateBuild } from './verify-private-build.mjs';

for (const scenario of ['正常', '原始索引', '重命名笔记', '打包正文', '压缩索引', '符号链接']) {
  test(`静态隐私检查：${scenario}`, async () => {
    const root = await mkdtemp(join(tmpdir(), 'private-build-'));
    try {
      const output = join(root, 'dist');
      const source = join(root, 'source');
      await mkdir(output);
      await mkdir(source);
      const note = '这是一段用于验证打包产物不会泄露学习笔记的独特正文，需要被隐私检查器识别。';
      await writeFile(join(source, 'private.md'), `# 私人笔记\n${note}\n`);
      await writeFile(join(source, 'index.json'), JSON.stringify({ title: note }, null, 2));
      await writeFile(join(output, 'index.html'), '<html>学习网站</html>');
      if (scenario === '原始索引') {
        await mkdir(join(output, 'data'));
        await writeFile(join(output, 'data/index.json'), '{}');
      } else if (scenario === '重命名笔记') {
        await writeFile(join(output, 'hidden.txt'), `# 私人笔记\n${note}\n`);
      } else if (scenario === '打包正文') {
        await writeFile(join(output, 'app.js'), `const text = ${JSON.stringify(note)};`);
      } else if (scenario === '压缩索引') {
        await writeFile(join(output, 'app.js'), `const data = ${JSON.stringify({ title: note })};`);
      } else if (scenario === '符号链接') {
        await symlink(source, join(output, 'assets'));
      }
      if (scenario === '正常') await verifyPrivateBuild(output, source);
      else await assert.rejects(verifyPrivateBuild(output, source));
    } finally {
      await rm(root, { recursive: true, force: true });
    }
  });
}

test('容器无源模式仍拒绝数据库与私人目录，默认模式不忽略缺失源', async () => {
  const root = await mkdtemp(join(tmpdir(), 'private-paths-'));
  try {
    await writeFile(join(root, 'index.html'), '<html>学习网站</html>');
    await verifyPrivateBuild(root, null);
    await assert.rejects(verifyPrivateBuild(root, join(root, '不存在的源')));
    await writeFile(join(root, 'app.db'), '数据库内容');
    await assert.rejects(verifyPrivateBuild(root, null));
  } finally {
    await rm(root, { recursive: true, force: true });
  }
});
