# Extraction pass: dwdg_house_style.md + dwdg_house_style_gap.md (+data.json)

76 rows. data.json holds measured practice data only (per-deck size/color
censuses), zero normative content. Format:
rule | source | machine-decidable | notes

## Part I - the official standard (verbatim layer)

1. 1 slide = 1 idea, written into the title | house:32 | no | judgement
2. Short sentences (subject+verb+complement) | house:37 | partial | length heuristics only
3. Slide carries facts supporting the title | house:39 | no |
4. Data appears clearly to support the idea | house:40 | no |
5. Sources into the footnote (superscript; "Source : 1. ...") | house:41,62 | partial | GATED: footnote family
6. Avoid subtitles | house:42 | partial | AMBIGUITY(b) resolved by A7 (strip = the banned object)
7. Don't hesitate to use 14 or 16 | house:43 | partial | AMBIGUITY(a) resolved by A1 (statement pages)
8. American English (program, not programme) | house:44 | partial | NO RULE EXISTS (gap A5)
9. Numbers: "." decimals, spaces between thousands | house:46 | yes | formatter yes; rendered-scan NO (gap A4)
10. Chart annotation: facts bold, unit light grey beneath | house:49-56 | yes | no check (gap A11)
11. "Display the guides" | house:60 | no | advisory to humans
12. Core text Arial, #262626 | house:81 | yes | NO typeface/color check (gaps A2/A3)
13. Titles: Trebuchet 22 green #00C259 | house:82 | yes | A3: verify vs theme (Futura), not Trebuchet; NO title-size check (gap A1)
14. Subtitles/secondary: Arial #262626 | house:83 | yes | tension w/ avoid-subtitles (A7)
15. Graph titles: Arial #262626 bold italic centered | house:84 | yes | no check
16. Graph units: Arial #6C6C6C below title centered | house:85 | yes | no check
17. Quotes: Arial #6C6C6C italic right-align | house:86 | yes | needs quote-role identification
18. Default text 12; never <10, never >16 | house:90 | yes | pipeline band is 11-14 (owner) - STANDARDS CONFLICT (A12)
19. Title 22 fixed except title-only slides | house:92 | yes | gap A1; measured practice = 20
20. Source size should be 8 | house:93 | yes | GATED: qa_typography footer_pt
21. Core text same size within a slide | house:94 | yes | GATED: one-content-size census
22. Use 2 bullet levels preferably | house:98 | yes | no check (gap A9, warn candidate)
23. Respect the bulleting format | house:100 | partial | checkable vs template
24. Respect the indent / use the ruler | house:101 | partial | indent values checkable
25. Don't insert text boxes (not formatted) | house:105 | partial | A8: clone-from-template satisfies the reason
26. Copy/paste a template text box | house:106 | no | workflow
27. Cannot group an original template text box | house:107 | no | PowerPoint limitation note
28. #00C259 boxes/main-chart/bullet color (w/ #008F43 per AMB c) | house:117 | yes | palette authority = theme (A5)
29. #D3F2E1/#CFFFE2 call-out/secondary boxes+charts | house:119 | yes |
30. #262626 most text | house:121 | yes |
31. #6C6C6C graph units and quotes | house:122 | yes |
32. #2683C6/#75B6E5/#FFC000 4th+ series | house:123 | yes | AMB d/e resolved: 73B5E4/BF9000 are swatch typos, excluded (A5)
33. Chart readability: lean, remove the unnecessary | house:155 | no |
34. Remove grid, remove axis when possible | house:157 | partial | tc rendering in OLE data
35. Not too many axis labels | house:158 | partial | no threshold stated
36. Chart titles Arial 12 bold centered | house:159 | yes | AMB f resolved as body/title pairs (A2)
37. Chart units below title, 12 italic #6C6C6C centered | house:160 | yes |
38. Waterfalls when appropriate | house:162 | no | zero waterfalls in practice
39. Half-page chart 10/12; full-page 12/14 | house:165 | yes | gap B2 (needs chart-fraction decl; tc jurisdiction)
40. Total/average highlighted in different color | house:167 | partial | gap B4 (is_total + ppttc fills)
41. Labelled bars horizontal; avoid vertical text | house:169 | yes | gap A8 (practice split, standard kept A6)
42. Data on bars / markers on lines | house:173 | partial | A9-classified chart-mark rule
43. Local number format (period decimal US/UK) | house:174 | yes | A4 house default period
44. Space-separated 1000s | house:176 | yes | gap A4 scan
45. Same number of decimals, precision-relevant | house:177 | partial | gap B1 (needs precision field)
46. Rank your data when appropriate | house:179 | no | stacked layout writes largest-first (F3)
47. Two same-unit charts: same scale or same graph | house:180 | partial | gap B3

## Part II/III adopted rulings

48. Palette authority = theme2.xml (dk1 262626, dk2 00C259, lt2 D3F2E1, accent1 008F43, accent3 CFFFE2, accent4 2683C6, accent5 FFC000, accent6 6C6C6C) | house:252 | yes | palette.yaml generated from theme (A5)
49. A1 structured layouts body 12; statement pages 14/16; bounds 10-16; same-size-per-slide | house:297 | yes | see A12 conflict
50. A2 half 10/12, full 12/14 | house:303 | yes | gap B2
51. A3 title 22 + source 8 as checks; typeface vs theme | house:307 | yes | source ✓ gated; title ✗ gap A1; typeface ✗ gap A2
52. A4 period decimal + space thousands house default | house:313 | yes | formatter ✓; scan gap A4
53. A5 palette.yaml from theme part, never the swatch page; 73B5E4/BF9000 excluded | house:318 | yes | ✓
54. A6 labelled bars horizontal - generator follows standard | house:323 | yes | gap A8
55. A7 never emit the decorative full-width subtitle strip; column headers stay | house:327 | yes | gap A7 (geometry recorded x0.62 y1.24 w12.16 h0.23)
56. A7n don't delete/retype slot_left_header on subTitle provenance | house:335 | yes | maintenance rule
57. A8 shape creation only by cloning template formatting | house:341 | partial | postprocess design honors
58. A9 data-on-bars is a chart-mark rule | house:348 | yes | classification only
59. Standard wins over project-derived rules on conflict | house:14 | no | meta-rule (owner 2026-08-26)
60. Part I never edited except ambiguity pointers | house:18 | yes | doc maintenance
61. house_style.md exempt from ASCII scan | house:9 | yes | scoped exemption
62. Part III rulings marked ruling/data-derived, never standard text | house:20 | partial |
63. Practice color drift NOT adopted (64D284, 2582C6, C19100, 9DB1CF, C30C3E, D6D7D9, near-black herd) | house:267 | yes | gap A3 covers conformance

## Gap-analysis doc additions

64. Standard-serving rules cite the standard in their why | gap:11 | partial | provenance annotation
65. Project-own rules listed with reasons for CEO strike-through | gap:12 | no |
66. Emit house number format unswitched | gap:38 | yes | ✓ formatter
67. Rendered-text 5+ digit scan + formatter unit test | gap:45 | yes | gap A4 (proposed, unbuilt)
68. US-English wordlist via style_rules phrase match | gap:74 | partial | gap A5 (proposed, unbuilt)
69. qa_pptx size checks: title 22, source 8, body 10-16 uniform | gap:96 | yes | partially superseded by qa_typography (band 11-14, footer 8); title unchecked (A1)
70. Capacity gate coupled to font-size rule | gap:92 | yes | ✓ estimator reads sizes
71. Chart-fraction declaration needed in mapping | gap:109 | yes | gap B2 prerequisite
72. Warn on vertical labelled bar in mapping | gap:111 | yes | gap A8
73. Same-scale check needs template pinning for tc | gap:114 | partial | gap B3
74. Refuse full-width text in strip band | gap:129 | yes | gap A7
75. lang attribute en-US in postprocess + qa assert | gap:176 | yes | gap A6 - TEXT_LANG is en-GB TODAY (verified 2026-09-04)
76. Typeface/color conformance in qa_pptx | gap:159 | yes | gaps A2/A3

Counts: 76 total; machine-decidable yes 42 / partial 21 / no 13.
