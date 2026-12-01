# Báo cáo Lab Day 17 - Agent Knowledge Base

**Họ tên:** Lý Hà Trân Trân · **MSSV:** 2A202603968 · **Provider / model:** `LLM_PROVIDER=openai` (endpoint Groq `https://api.groq.com/openai/v1`), `MODEL_STRONG=openai/gpt-oss-120b`, `MODEL_FAST=openai/gpt-oss-20b`

## 0. Đọc repo (mục 0.1)

1. Benchmark công bằng vì sáu hệ thống dùng cùng generator, cùng 25 câu và cùng quy tắc judge; chỉ retrieval/traversal thay đổi. Mỗi câu chạy trên một thread, `llm.imap()` cộng usage của các thread con vào counter cha, nên lời gọi và token song song đều được tính.
2. Trang `examples-advancednodestyles` có `url`, `title`, `section`, `prev`, `next`, `links` và `symbols`. `prev/next` tạo `NEXT`, `links` tạo `LINKS_TO`, `symbols` tạo `MENTIONS`, còn `section` tạo `IN_SECTION`.
3. Corpus có 13 single-hop, 4 multi-hop, 3 cross-component, 2 aggregation, 2 unanswerable và 1 conflict. Tôi dự đoán flat RAG yếu ở aggregation, cross-component/multi-hop và conflict vì phải gom nhiều trang hoặc tránh bẫy chọn một phía.

## 1. Khám phá corpus

| Section | Số trang |
|---|---|
| timeline-js | 24 |
| timeline-react | 21 |
| examples | 13 |
| features | 12 |
| installing | 10 |
| basics | 8 |
| best-practices | 7 |
| integrations | 6 |
| about | 5 |
| graph-nexus | 3 |
| site | 1 |

Trang dài nhất: `graph-nexus-timeline-js-api` (41 246 ký tự); ngắn nhất: `examples-teammessages` (105 ký tự); trung vị 2841 ký tự. Có 16 cặp trang gần trùng. Top symbol: `Chart.load` (12 trang), `Chart.layout` (10), `Chart.foreground` (8), `Chart.merge`, `Chart.options`, `Chart.expand`, `Chart.setProperties`, `Graph.neighbours` (mỗi loại 6 trang).

Corpus vừa có trang ngắn, vừa có trang API rất dài, nên chunk fixed có thể tách thông tin và chunk heading có thể tạo nhiều đoạn nhỏ. React và JavaScript có 16 cặp gần trùng, trong khi nhiều API có tên gần nhau; đây là bối cảnh khó cho chunk-level retrieval.

## 2. Chunking, BM25, flat RAG

| Câu hỏi | Gold page | `fixed` top-6 có gold? | `heading` top-6 có gold? |
|---|---|---|---|
| q01 | graph-nexus-integrations-webgl | có | có |
| q02 | graph-nexus-integrations-webgl | có | có |
| q03 | graph-nexus-basics-layout-basics | có | có |
| q04 | graph-nexus-basics-combos, graph-nexus-basics-layout-basics | có | có |
| q05 | graph-nexus-features-self-links | có | có |
| q06 | graph-nexus-features-self-links, graph-nexus-features-graph-centrality | có | có |
| q11 | pdf-export, security, third-party-libraries | có | có |
| q18 | deprecation-process, upgrading | có | có |
| q23 | performance, combos, layout-basics | có | có |

Hai cách chunk hoà nhau: cả fixed và heading đều đạt 23/23, tức gold page nằm trong top-6 chunk ở tất cả câu có gold trong bài. Fixed có 499 chunk, heading có 798 chunk. Breadcrumb được nối thêm vào chunk dưới dạng section/page, bổ sung từ ngữ ngữ cảnh cho BM25; tokenizer tách `camelCase` thành các token đối sánh được thay vì coi cả `GraphNexus.webGLSupport` là chuỗi duy nhất.

## 3. Agentic loop

| Câu | Số bước | Chuỗi hành động | Dừng vì |
|---|---|---|---|
| q01 (dừng bước 1) | 1 | `answer(Call GraphNexus.webGLSupport())` | `sufficient=True` |
| q13 (cần tìm lại) | 2 | `search(closed groups replaced…)` → `answer(…)` | Search bổ sung rồi đủ evidence |
| q24 | 2 | `search(commercial Nexus license cost…)` (+1 chunk) → `search(Nexus commercial license cost…)` (+0) | Bị kẹt: lần search thứ 2 không thêm chunk mới; `sufficient=False`, câu trả lời abstain |
| q25 | 2 | `search(Graph Nexus Svelte installation…)` (+4 chunk) → cùng truy vấn (+0) | Bị kẹt: lần search thứ 2 không thêm chunk mới; `sufficient=False`, câu trả lời abstain |

Agentic dùng 2,1 lời gọi/câu và 1783/489 token vào/ra, so với flat là 1,0 lời gọi và 1063/232 token. Mỗi câu agentic tốn thêm 1,1 lời gọi, 720 token vào, 257 token ra và khoảng $0,00011; độ trễ trung bình tăng 2,43 giây/câu (3,76 s so với 1,33 s, gấp 2,83×).

## 4. Compiled wiki

- Conflict tìm được: **`CONFLICT: Layout list includes Tweak in the supplier-network example [examples-suppliernetwork] vs. the data-centre example does not mention Tweak [examples-view3d].`** Kiểm tra trang gốc: `examples-suppliernetwork` có 1 dòng chứa `Tweak`; `examples-view3d` có 0 dòng. Một trang chỉ không nhắc tới Tweak chưa chứng minh hai trang mâu thuẫn; ví dụ có thể dùng layout khác hoặc không liệt kê đầy đủ. Vì vậy đây là kết luận conflict có khả năng **báo nhầm (false positive)**, không phải mâu thuẫn thực được xác nhận.
- Chi phí index wiki (`out/index_costs.json`): 130 lời gọi, 174 157 token vào / 126 972 token ra, 408,7 giây LLM, $0,0645 (110 trang, 20 topic, 16 trang gần trùng, 2 dòng conflict).

## 5. Knowledge graph

Tổng: 1051 node, 3925 cạnh; lớp LLM: 110 lời gọi, 134 631/208 630 token, $0,1454.

| Loại node / quan hệ | Số lượng | Lớp |
|---|---|---|
| Page / Section / Symbol / Object | 110 / 11 / 266 / 11 | deterministic |
| Value / Option / Feature / Method / Component | 185 / 124 / 121 / 73 / 67 | llm |
| Library / Event / Mode | 35 / 28 / 20 | llm |
| MENTIONS / LINKS_TO / MEMBER_OF / IN_SECTION / NEXT | 434 / 347 / 256 / 110 / 95 | deterministic |
| REQUIRES / CONFIGURED_BY / PART_OF / DEFAULT_IS | 237 / 196 / 176 / 105 | llm |
| IGNORES / ALTERNATIVE_TO / INCOMPATIBLE_WITH / REPLACED_BY | 43 / 40 / 27 / 10 | llm |
| MENTIONED_IN / RELATED | 1129 / 720 | derived |

- Trong 875 candidate đọc từ `out/cache/llm_cache.jsonl`, tự đo bằng cùng quy tắc của `extract_triples()` trong `kb/graph_build.py`: 2 candidate (~0,23%) bị loại do sai ontology/record trống; 10 candidate (~1,14%) bị loại do evidence không khớp trang. Sau lọc và deduplication, `out/triples.jsonl` giữ 834 triple.
- Triple hữu ích: `(shading) -[DEFAULT_IS]-> (false)` nêu mặc định chính xác; `(timeline.markers) -[CONFIGURED_BY]-> (milliseconds)` liên kết API với đơn vị thời gian; `(PDF export) -[PART_OF]-> (Nexus)` nối export với thư viện.
- Một triple sai lọt qua bộ lọc: `Beta features -[ALTERNATIVE_TO]-> Alpha features`, evidence `"Some Alpha features become Beta features..."`. Evidence hợp lệ và quan hệ thuộc ontology, nhưng semantic thực ra là alpha phát triển thành beta chứ không phải hai lựa chọn thay thế.

## 6. GraphRAG

- q11: seeds là `ent:pdf export`, `ent:nexus`, và các trang third-party-libraries, security, basics-architecture. Subgraph có 128 node/309 cạnh; context graph gồm `features-pdf-export`, `features-chart-export`, `about-security`, `basics-architecture`, `installing-using-graph-nexus-with-rollup`, `integrations-third-party-libraries`. Flat top-6 gần trùng và còn có `graph-nexus`, nhưng cả hai đều recall 1.0. Mỗi hệ thống q11 chỉ score 0.5 vì cùng không nêu mâu thuẫn documentation.
- Bỏ hub cut-off (40 → không giới hạn) làm q11 tăng từ 128 node/309 cạnh lên 285 node/820 cạnh. Trang context vẫn là cùng 6 trang và câu trả lời vẫn nêu PDFKit/SVG-to-PDFKit, nhưng không nêu contradiction; cut-off loại nhiễu hub ở chi phí thêm 157 node/511 cạnh mà không cải thiện câu trả lời.

## 7. Benchmark

| system | accuracy | gold-page recall | latency (s) | LLM calls | tokens in / out | cost / q (USD) | errors |
|---|---|---|---|---|---|---|---|
| closed_book | 44% | 0% | 2.46 | 1.0 | 115 / 445 | 0.0003 | 0 |
| flat | 88% | 93% | 1.33 | 1.0 | 1063 / 232 | 0.0003 | 0 |
| agentic | 90% | 92% | 3.76 | 2.1 | 1783 / 489 | 0.0004 | 0 |
| wiki | 38% | 36% | 1.56 | 1.0 | 2074 / 258 | 0.0005 | 0 |
| graph | 82% | 84% | 1.67 | 1.0 | 2596 / 264 | 0.0005 | 0 |
| hybrid | 84% | 98% | 1.58 | 1.0 | 2744 / 264 | 0.0006 | 0 |

1. Agentic thắng single-hop (96%) và là accuracy tổng cao nhất (90%). Hybrid thắng multi-hop (100%) và có 100% ở unanswerable. Cross-component: flat/agentic/graph đạt 100%, hybrid chỉ 50% vì q14 (0.0) và q09 (0.5). Aggregation tốt nhất là flat/graph/hybrid ở 75%; wiki 0%; conflict 50% cho mọi hệ thống. Ví dụ q18 cho hybrid 1.0 vì nối deprecation-process với upgrading, còn wiki thường trả "docs không cover" ở q09/q10/q20.
2. Recall cao không đảm bảo accuracy: hybrid recall 98% nhưng accuracy 84%; flat recall 93%/accuracy 88%; graph recall 84%/accuracy 82%. Ở q11, flat/graph/hybrid đều recall 1.0 nhưng score 0.5 vì nêu PDFKit mà bỏ contradiction. Ở q07, flat/graph/hybrid recall 1.0 nhưng chỉ score 0.5 vì thiếu betweenness hoặc phân loại chưa đầy đủ.
3. Wiki và graph đều đắt hơn flat ở mỗi câu: wiki $0,00047, graph $0,00055, trong khi flat $0,00030. Vì không có khoản tiết kiệm/câu để bù chi phí index một lần ($0,0645 cho wiki, $0,1454 cho graph), cả hai đều không có điểm hoà vốn trong benchmark hiện tại; chạy càng nhiều câu, khoảng cách chi phí càng mở rộng.
4. Kiểm tra tay 5 câu mẫu: q01/closed_book, q03/wiki, q07/agentic, q19/flat, q23/graph đều đồng ý với judge 5/5. Với q19/flat, tôi đồng ý score 0.5 vì câu trả lời nêu đúng thay đổi namespace và wildcard import, nhưng sai cú pháp import cụ thể và một chi tiết tên namespace; vậy nó chỉ đúng một phần chứ không đầy đủ và chính xác. Judge dùng cùng strong model với generator nên có thể thiên lệch xác nhận/tự-preference hoặc đánh giá theo phong cách thay vì nội dung.

Giới hạn: mẫu chỉ 25 câu, single-hop chiếm 13/25 và một lần chạy/cached rerun; latency được replay từ cache. Giá `$` là giá Groq đặt trong `.env` (gpt-oss-120b 0,15/0,60, gpt-oss-20b 0,075/0,30 USD/1M token vào/ra), lấy từ trang tổng hợp, chưa đối chiếu với trang giá chính thức của Groq; thực tế lab chạy trên tài khoản Groq có billing; judge được loại khỏi cost của benchmark nhưng cùng model strong có thể thiên lệch.

Thay đổi ngoài các TODO và sự cố trong quá trình chạy:
- `kb/llm.py`: provider `openai` dùng `max_completion_tokens=max(max_tokens, LLM_MIN_MAX_TOKENS)` (đặt 4096). Không có mức sàn này, `gpt-oss` (model suy luận) tiêu hết 1024 token cho phần suy luận và trả về rỗng: ở lần build graph đầu tiên 86/110 lời gọi trích triple bị rỗng.
- `judge` ban đầu đọc đáp án tham chiếu từ trường không tồn tại nên prompt không có reference; khi đó closed_book đạt 98%. Sau khi sửa để đọc `expected`, closed_book còn 44%. Bảng trên là kết quả sau khi sửa.
- Provider: thử Gemini trước nhưng free tier chỉ cho 20 request/ngày/model (và các model 2.5 trả 404), nên chuyển sang Groq qua endpoint tương thích OpenAI.
- Một lần chạy agentic q07 gặp lỗi 400 tạm thời từ Groq ("Tool choice is none, but model called a tool"); chạy lại câu đó thì hết lỗi.

## 8. Khuyến nghị

*"Với một bộ tài liệu SDK thật của công ty, tôi sẽ chọn agentic RAG làm baseline cho QA dài vì nó đạt accuracy cao nhất 90%, single-hop 96% và chỉ dùng 2,1 LLM call/câu."*

Hybrid đáng cân nhắc cho workload nhiều multi-hop vì đạt 100% ở nhóm đó và recall 98%, dù cost/câu cao nhất $0,0006. Tuy nhiên, agentic chỉ hơn flat 2 điểm phần trăm accuracy (90% so với 88%) trong khi trung bình 2,1 so với 1,0 LLM call/câu và độ trễ 3,76 giây so với 1,33 giây; nếu chi phí hoặc độ trễ quan trọng, flat có thể là lựa chọn tốt hơn.

Wiki chỉ nên dùng để tóm tắt/navigate, không dùng đơn độc cho QA vì accuracy 38%; cần quy trình nêu nguồn và kiểm tra conflict. Graph phù hợp truy vấn thực thể/phụ thuộc và có recall 84%/accuracy 82%, nhưng chi phí index $0,1454 và cost/câu $0,00055 cao hơn flat nên không có điểm hoà vốn trong mẫu cost hiện tại.
