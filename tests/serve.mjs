import { createServer } from 'node:http';
import { createReadStream } from 'node:fs';
import { stat } from 'node:fs/promises';
import path from 'node:path';

const root = path.resolve('dist');
const prefix = '/bijamandal-reconstruction/';
const contentTypes = {
  '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.glb': 'model/gltf-binary',
};

createServer(async (req, res) => {
  const { pathname } = new URL(req.url, 'http://localhost');
  const file = path.resolve(root, pathname.slice(prefix.length) || 'index.html');
  if (pathname.startsWith(prefix) && file.startsWith(root + path.sep)) {
    try {
      if ((await stat(file)).isFile()) {
        res.setHeader('Content-Type', contentTypes[path.extname(file)] ?? 'application/octet-stream');
        createReadStream(file).pipe(res);
        return;
      }
    } catch (error) {
      if (error.code !== 'ENOENT') throw error;
    }
  }
  res.writeHead(404).end();
}).listen(4173);
