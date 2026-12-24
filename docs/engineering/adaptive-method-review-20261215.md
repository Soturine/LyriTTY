# Adaptive engineering and evaluation review — LyriTTY

2026-12-15 | Documentary review / PROPOSED / tests NOT_RUN. Scope: README and open PR metadata, not full source/runtime audit.

## Observed baseline
Conceito de animação de letras de música em terminal, com timeline e mídia.

## Method selection and rationale
Prototipagem e avaliação criativa humana para experiência; contratos de tempo e propriedades para sincronização, seek, Unicode e exportação. Comparar técnicas de rendering e integração atuais sem fixar um método único.

## Candidate qualification scenarios
Texto original/licenciado e timeline sintética: buscar posição, pausar e retomar preserva sincronização; Unicode e terminal pequeno não truncam indevidamente; exportação reproduzível dentro de tolerância. Avaliar alternativas visuais válidas.

## Boundaries and next evidence
Não copiar letras protegidas, não executar mídia externa sem licença nem declarar sincronização validada. Preservar escopo local e provenance.

## Adaptive lifecycle decision
For permitted material changes inspect actual requirements, code, decisions and risk. Compare current approach, alternatives, hybrid and simplification/no change. Research current primary sources when material and authorized; record date/version, evidence, fit, cost and limits. No fixed registry, mandatory TDD or indiscriminate removal of deterministic checks. Preserve approved criteria and distinguish actual evidence from mock; qualify the evaluator. Reassess when evidence changes. Use smallest sufficient process; no new dependencies or universal gate. All scenarios NOT_RUN and subject to the boundaries above.

## Research leads (recheck at adoption)
- https://www.w3.org/WAI/test-evaluate/
- https://standards.ieee.org/ieee/29119-4/7500/

## Worked timeline and editorial qualification (NOT_RUN)

Trace the actual timebase, lyric input and output contracts before choosing changes. Use an original fictional lyric with three timestamped lines, one pause, a seek backwards and a restart; independently derive which line should be active under the documented interval semantics. A different animation or rendering may pass if synchronization, readability and controls satisfy the intended experience. Test boundary times and malformed/missing timestamps separately from a human viewing session. When export exists, reopen the actual artifact and compare timing/content rather than only process status. Compare current implementation and a minimal correction with the same fixture; record version, time source, timing tolerance and observed result. No third-party lyrics or performance claim. [W3C WAI](https://www.w3.org/WAI/test-evaluate/).

### Auditoria dos contratos de timeline e paridade semântica (2026-12-15)

Baseline `eab70a47d45fd529d8e66a6476b2fc560dc18b67`, 29 blobs, sem aplicação identificada. [docs/architecture/timeline-and-rendering.md](https://github.com/Soturine/LyriTTY/blob/eab70a47d45fd529d8e66a6476b2fc560dc18b67/docs/architecture/timeline-and-rendering.md) já descreve ordenação start/source_order, duplicatas preservadas, intervalos half-open, negativos inativos, grapheme clusters, snapshots semânticos TUI/MP4 e exemplo original de seek/pause. Pseudocódigo é ilustrativo; 50ms é meta aspiracional, não medida. Não duplicar esse plano ou exigir igualdade binária de encoding/plataforma.

Primeira fatia: parser de exemplo original, timeline pura e relógio fake. Contratos determinísticos em fronteiras, propriedades de ordenação/seek e replay, metamórfico para offsets permitidos e redução de movimento; testar acentos combinados, emoji e timestamp duplicado, sem fatiar codepoints. Paridade de cue ID/estado lógico entre renderers; imagens/fontes distintas podem ser legítimas. Integração ffprobe/encoder em mídia sintética autorizada, medição de erro temporal com quantização e jitter separados; UX/accessibility por observação humana. Comparar implementação atual planejada, bibliotecas de parsing/render e mecanismos de sincronização quando houver fatia; pesquisar opções atuais e direitos antes de incorporar música/artefato. Sem implementação ou mídia executada, nenhuma música protegida incluída. NOT_RUN.
