import { readFileSync, writeFileSync } from 'node:fs';
import { parseDiagram } from '@/codec';
import { serializeDocument } from '@/domain';
import { prepareSvgExport } from '@/interop';

// usage: render <diagram code file> <out.svg | out.sketchdraw> [pageId]
const [, , input, output, pageArg] = process.argv;
if (!input || !output) {
  console.error('usage: render <diagram code file> <out.svg | out.sketchdraw> [pageId]');
  process.exit(2);
}
const parsed = parseDiagram(readFileSync(input, 'utf8'));
for (const d of parsed.diagnostics) {
  console.error(`${d.severity.toUpperCase()} ${d.code} line ${d.line}: ${d.message}`);
}
if (!parsed.ok) process.exit(1);

if (output.endsWith('.sketchdraw')) {
  writeFileSync(output, serializeDocument(parsed.document) + '\n', 'utf8');
  console.error(`wrote ${output} (native document)`);
} else {
  const result = prepareSvgExport(parsed.document, pageArg ? { pageId: pageArg } : {});
  for (const d of result.diagnostics) {
    if (d.code !== 'FONT_RENDERING_DEPENDENT' && d.code !== 'SEMANTICS_IN_METADATA') {
      console.error(`EXPORT ${d.code}: ${d.message}`);
    }
  }
  writeFileSync(output, result.contents, 'utf8');
  console.error(`wrote ${output} (${result.contents.length} chars, embedsDocument=${result.embedsDocument})`);
}
