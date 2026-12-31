import { readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

// Budgets in KiB after minification, set from the 14 October build plus a small margin.
// Lower them when a chunk shrinks; raising one requires a documented reason.
// 16 October: three moved from metalRendering to its own `three` chunk and React from jsx-runtime to
// motifProperties when a second lazy 3D view (PlatesPreview3D) was added; the total budget is unchanged.
// 18 October: splitting App into hooks and shell components adds about 10 KiB to main, the prop and
// field names that minification keeps; the shared React chunk is now named after sheet instead of
// motifProperties, with the same content. The total budget is unchanged.
// 25 October: `sheet` was the code shared by main and the shadcn probe page (React, base-ui, effect),
// not the sheet view. The probe left the production build, so the startup libraries are now the named
// `vendor` chunk with the former sheet budget; React joined it from jsx-runtime. Rarely opened dialogs
// and the thickness study load on demand, which leaves main about 70 KiB under its budget.
// 25 October (V8): findings drawn on the 3D plate need three's Sprite and SpriteMaterial, about 3 KiB;
// `three` goes from 600 to 605 KiB, the total budget is unchanged.
// 27 October: the result view amplifies the displacement and colours the stress field on the GPU (morph targets
// and a shader ramp) instead of rebuilding its buffers; the field material and the exact normal targets add
// about 2.2 KiB to Plate3D, which goes from 40 to 43 KiB. The total budget is unchanged.
// 27 October: the garden scene's sun (solar position, shadow box fitted to the cast shadow, month, hour, facing and
// latitude controls) adds about 5.3 KiB to Plate3D, which goes from 43 to 48 KiB. The total budget is unchanged.
// 28 October: the procedural garden (sky dome reflected by the metal, textured lawn and gravel, shrubs) grew the set
// built by createPresentation past metalRendering's budget (23.4 KiB). The set and its scale references moved to
// view3d/presentation, which only the 3D view imports: the bending view opened from the project dialogs no longer
// loads them. metalRendering keeps the shared materials and studio light and goes from 20 to 18 KiB (16.9 KiB);
// Plate3D takes the set and goes from 48 to 56 KiB (54.0 KiB). The total budget is unchanged.
// 1 November: the finishes are built from photographed CC0 scans (public/materials). metalRendering gains the
// shader that breaks the tile repetition, the edge maps re-tinted from the scanned rust and the swap to the scanned
// maps: 16.9 → 19.6 KiB, budget 18 → 20. Composing the scans and loading the HDR environments (with three's HDR
// loader) live in lazy chunks, `scans` and `environments`. The loader still needs core classes three had tree-shaken
// (DataTextureLoader, half-float utilities): three goes from 602.3 to 609.3 KiB, budget 605 → 610. The total
// budget is unchanged.
// 3 November: three r186 → r187 adds 4.8 KiB (PMREM on cube render targets, EON rough diffuse): three goes from
// 609.3 to 614.1 KiB, budget 610 → 615. The scanned finishes compose in a worker: `scanWorker` (6.8 KiB) and its
// page-side queue `scanComposer` (6.0 KiB) load on demand with the 3D view; with r187 the total reaches 1 860.0 KiB,
// budget 1 850 → 1 865.
// 3 November, M2: the catalogue goes from 7 finishes to 19 in six materials. metalRendering, which carries it, reaches
// 21.9 KiB, budget 20 → 23. With the zinc spangle in the worker the total reaches 1 865.7 KiB, budget 1 865 → 1 870.
// 12 November: the placement dialog estimates close cuts while the motif is placed (motifGaps: applying the
// worker's gap table to a framing, the wording, the table session). The 5.3 KiB are in the lazy ImportFramingDialog
// chunk (10.5 → 15.7 KiB); main is unchanged. The total reaches 1 872.0 KiB, budget 1 870 → 1 875.
// 16 December, recette 2.4: proposals of the junction, AI retouch and search panels become applicable, and a refused
// proposal or finding repair says why instead of a generic interruption. main reaches 530.3 KiB, budget 530 → 532.
// 17 December, recette 2.4: the third pass fixes (decimal comma, refusals placed by the Paramètres sheet, sheet kept
// mounted, imported projects listed, one-click repair shown alone) and the protected zones shared by the junction,
// AI retouch and search tools bring main to 532.1 KiB, budget 532 → 533.
// 21 December, roadmap A2: forwarding protected zones and fail-closed contract validation across all correction,
// apply, undo/redo and recipe commands brings main to 533.4 KiB, budget 533 → 534; total JS (2 124.0 KiB) stays under 2 125.
// 21 December, roadmap A3 (D11): BriefArbitration Effect contract and scope helpers bring main to 535.7 KiB (budget 534 → 536);
// together with the lazy CuttingPromptWorkflow arbitration UI (+4.5 kB), total JS reaches 2 130.7 KiB (budget 2 125 → 2 135).
// 21 December, roadmap A4: missing-Documents import recovery and closed-select Alt+1..4 guard bring main to 536.7 KiB (budget 536 → 537); total JS 2 131.9 KiB stays under 2 135.
// 21 December, roadmap B1: CompositionIntent & explainCompositionDrivers in cuttingPrompt.ts bring main to 538.4 KiB (budget 537 → 539), and the lazy IdeaStep controls (+5.1 kB) bring total JS to 2 138.6 KiB (budget 2 135 → 2 140).
// 21 December, roadmap B3: CompositionParameters & CompositionVariants Effect contracts bring main to 541.7 KiB (budget 539 → 542), and the lazy CompositionVariantsPanel chunk (7.39 kB) brings total JS to 2 149.2 KiB (budget 2 140 → 2 150).
// 21 December, roadmap B4: derive_composition_variant, CompositionConsequences & CompositionSeamSummary Effect contracts bring main to 543.0 KiB (budget 542 → 544), and the lazy CompositionVariantsPanel actions/consequences UI (12.48 kB) brings total JS to 2 155.5 KiB (budget 2 150 → 2 158).
// 21 December, roadmap B5: prepare_ai_retouch_handoff, AiRetouchHandoff, AiRetouchArchiveCheck Effect contracts and targeted AI retouch recovery codes bring main to 545.2 KiB (budget 544 → 546), and the lazy AiRetouchPanel handoff/archive UI (10.57 kB) brings total JS to 2 162.7 KiB (budget 2 158 → 2 165).
// 21 December, roadmap B6: 5-family composition layouts and CompositionLibrary/Provenance Effect contracts bring main to 546.6 KiB (budget 546 → 548), and the lazy CompositionVariantsPanel 5-family + local library UI (14.69 kB) brings total JS to 2 166.3 KiB (budget 2 165 → 2 168).
// 21 December, roadmap C1: opt-in workerTrace instrumentation across workerScheduler & workerService adds 1.6 KiB to main (548.3 KiB, budget 548 → 550; total JS 2 167.9 KiB stays under 2 168).
// 22 December, roadmap C6: main goes from 549.7 to 490.3 KiB and three from 614.1 to 597.1 KiB; vendor is unchanged.
// The motif catalogue is checked and compacted while building (bundlePlugins.ts), Tauri's window and webview API give
// way to two direct calls, the brief's prompt writer and the self-weight calculation load with their dialogs, three
// loses the indentation of its shaders and an animation system nothing uses. Budgets 550 → 493 and 615 → 600.
// 24 December: saving stays open while the entry is copied for recovery, and follows that copy. main reaches 500.2 KiB,
// budget 500 → 501; the total (2 232.1 KiB) stays under 2 234.
// 24 December, lot F: the contracts of eight worker operations (questions, laser zones, coupon, lot, quotes) and the
// list of DXF checks bring main to 515.6 KiB, budget 506 → 517. The four screens load on demand with the workshop
// dossier and the cutting step; they bring the total to 2 310.9 KiB, budget 2 268 → 2 313.
// 25 December, roadmap L3: main goes from 521.1 to 472.9 KiB, budget 522 → 480. The workshop dossier (31.6 KiB) and the
// recipe of « Corrections réversibles » (18.4 KiB) leave the startup code and are fetched once a project is on screen;
// vendor is unchanged (487.1 KiB). metalRendering, split since its budget was set, is at 10.8 KiB: 23 → 12.
const budgets = [
  ['main', 482],
  ['three', 600],
  ['metalRendering', 12],
  ['vendor', 500],
  ['WorkshopBending', 70],
  ['Plate3D', 78],
];
const defaultBudget = 120;
// 16 November: the catalogue self-weight viewer, checked parameter recombination and
// CPU 3D fallback add 17 KiB in lazy chunks; startup remains within its existing budget.
// 16 November: reduced nonlinear solver in its CPU worker, resource validation and
// load/unload controls add 21 KiB on demand; main and vendor budgets are unchanged.
// 28 November: TechnicalGuide (23 KiB lazy), OxymaxPublished & WorkshopStock, local AI brief
// controls, and Plate3D deflection/debug split (with lazy captureCanvas, loadOverlayGroup,
// findingSprites and ModelAssessment keeping Plate3D under 56 KiB and startup main/vendor
// unchanged) bring total JS to ~1 971 KiB; total budget 1 920 → 1 990.
// 1 December, D1: independent workspace panes, criterion filtering and the 3D scope popover
// bring the measured total to 1 991.6 KiB. Per-chunk limits stay unchanged.
// D2 adds cut-edge snapping and the protected-zone drawing in the brief, sharing the
// dimensioned panel frame. Total JS is 1 995.9 KiB; the individual chunk limits still hold.
// D3 adds clipboard and drop imports plus the lazy side-by-side cut comparison.
// D4 adopts the Base UI panel picker in the comparison dialog (~35 KiB including shared helpers).
// The picker loads on demand; the existing startup, renderer and other chunk limits still apply.
// 1 December: workshop profile schema 6 (long bridges, open area, handling mass) and the checked
// traverse section in the site dialog add 4.6 KiB to the lazy WorkshopProfile, SiteDialog and
// display chunks. Total JS is 2 046.9 KiB; the budget leaves about 8 KiB so that the next small
// lazy addition does not need a new ceiling. Startup chunk limits are unchanged.
// 1 December: typed Gauss stress evidence and the two-phase mesh comparison table
// bring the measured total to 2 057.1 KiB. Per-chunk limits stay unchanged.
// 14 December, P0 · 1 & P0 · 2: brief contradiction check, protected-drawing junction
// reinforcement contracts, and the lazy JunctionReinforcePanel comparator (5.5 KiB)
// bring the measured total to 2 072.4 KiB. Per-chunk limits stay unchanged.
// 14 December, P1 · 3 & P1 · 4: lazy PrivacySightlinePanel (4.6 KiB), lazy
// MechanicalSolutionsPanel (6.3 KiB) and their Effect contracts bring the measured
// total to 2 088.2 KiB. Per-chunk startup and renderer limits stay unchanged.
// 14 December, P1 · 5 & Decision Sheet: lazy DecisionSheetPanel (2.6 KiB), lazy
// AiRetouchPanel (5.0 KiB) and their Effect contracts bring the measured total to
// 2 098.5 KiB. All per-chunk startup and renderer limits stay unchanged.
// 16 December: the lazy ReinforcementSearchPanel (4.5 KiB) and the reinforcement search contracts
// (screened rounds, cutting repairs, offset and fill steps) bring the measured total to 2 105.5 KiB;
// budget 2 105 → 2 110. All per-chunk startup and renderer limits stay unchanged.
// 16 December, roadmap 1.3, 1.5 and 2.1: protected zones and the calculated case in the reinforcement search (shared
// ProtectedZonesEditor and RectInputs chunks), the repair_finding contract and the « Corriger ce constat » action
// bring the measured total to 2 111.5 KiB; budget 2 110 → 2 115. Per-chunk limits stay unchanged. Loading the motif
// catalogue by fetch would save about 21 KiB but splits main into some twenty chunks through top-level await; not
// taken here.
// 16 December, roadmap 2.2 & 2.3: the recorded privacy status and Oxymax's reply (the SupplierResponse form in the
// dossier chunk, its Effect contracts and two worker operations) bring the measured total to 2 119.5 KiB; budget
// 2 115 → 2 125. Per-chunk limits stay unchanged.
// 22 December, roadmap C4: the reinforcement search reports its simultaneous runs (Effect contract in main, note in the
// lazy panel) and its lack of memory; budget 2 168 → 2 170. main stays under 550.
// 22 December, roadmap C5: the progressive preview contract, its labels and the message of an abandoned search bring the
// total to 2 170.2 KiB; budget 2 170 → 2 172. main stays under 550.
// 22 December, roadmap C6: 2 120.5 KiB after the reductions described above; budget 2 172 → 2 125.
// 23 December, photographs taken outdoors: the colour readings (Effect contracts and messages in main and
// journeyMessages, thumbnails in the lazy ImportPreviewDialog) bring the total to 2 129.3 KiB; budget 2 125 → 2 130.
// main stays under 493.
// 23 December, photographs taken at an angle: the lazy StraightenDialog (7.8 KiB) and the straightening contracts bring
// the total to 2 140.0 KiB; budget 2 130 → 2 142. browserFiles gets a named chunk, so that main stays under 493.
// 23 December, crowded findings: choosing which markers keep their number (findingPlaces, shared by the drawing and the
// lazy 3D sprites) brings the total to 2 142.4 KiB; budget 2 142 → 2 144. Per-chunk limits stay unchanged.
// 23 December, library in three sections (D1): the filters by use and open area, the saved drawings of the projects and
// their contract bring the total to 2 149.9 KiB; budget 2 144 → 2 151. LocalProjects becomes lazy, so main stays under 493.
// 23 December, one pane at a time (D2): the pane model, the bar above the panes, the proposal bar and the remembered views
// bring the total to 2 152.8 KiB; budget 2 151 → 2 154. main stays under 493.
// 23 December, layers of the 2D plan (D3): the layers, their legend and the magnifier are lazy (7.1 KiB). The window on a
// zoomed plate, the « Calques » menu and the local widths of the findings stay with the drawing: main reaches 496.2 KiB,
// budget 493 → 497. The total reaches 2 169.1 KiB; budget 2 154 → 2 170.
// 23 December, before and after (D4): the comparator of drawings (8.0 KiB), its two dialogs and the common 3D view are lazy.
// Main takes the contracts of compare_cuttings and one button: 496.5 → 497.7 KiB, budget 497 → 499. The core of Lucide joins
// `vendor` (484.1 → 487.1 KiB) instead of moving into main. The total reaches 2 185.6 KiB; budget 2 170 → 2 187.
// 23 December, material rendering (D5): the raking studio, its neutral paper, the backlight command and the visual arris of
// the cut edges, all in the lazy 3D chunks. The total reaches 2 187.7 KiB; budget 2 187 → 2 190.
// 23 December, richer Corten: clouds, golden grains and mill-scale flecks composed over the scans (counted twice, page and
// worker), and the evolution that plays a year. The total reaches 2 192.1 KiB; budget 2 190 → 2 194.
// 24 December, situation view (D6): the observer's camera, the ground, declared supports and target join the set in Plate3D
// (55.3 → 63.3 KiB; budget 56 → 66). The settings, the photo's marks and the sun fields load on demand (9.6 KiB) and the
// geometry shared with the sightline measurement is its own chunk (6.6 KiB). Total 2 215.1 KiB; budget 2 194 → 2 218.
// Same day: photographed places and dressed people replace the drawn lawn and mannequin of that view: projection of the
// panorama, its light and ground shade, reading of the figures. Plate3D 71.3 KiB (66 → 74), total 2 225.4 KiB (→ 2 230).
// 24 December, accessibility (D7): the 3D view's keys, its description and the probe by coordinates join Plate3D (71.3 →
// 74.3 KiB, budget 74 → 76). main takes the announcements, the titles and the 3D view brought into sight at 200 %:
// 499.5 KiB, budget 499 → 500. Total 2 231.5 KiB; budget 2 230 → 2 234.
// 24 December, privacy need (E1, E2): several named situations, each with its limit and verdict, add 6 KiB to the lazy
// PrivacySightlinePanel; main stays within 501. Total 2 238.3 KiB; budget 2 234 → 2 240.
// 24 December, another format (E3): the lazy FormatAdaptationDialog (9.9 KiB) and its contracts, read by main
// (500.2 → 502.6 KiB, budget 501 → 504). Total 2 251.0 KiB; budget 2 240 → 2 254.
// Same day, a series of panels (E4): the lazy PanelSeriesDialog and its contracts, read by main (502.6 → 504.1 KiB,
// budget 504 → 506). Total 2 259.6 KiB; budget 2 254 → 2 262.
// Same day, metal added where the target is seen (E5): cards of the lazy PrivacySightlinePanel (15.5 KiB) and contracts;
// main stays within 506. Total 2 266.0 KiB; budget 2 262 → 2 268.
// 24 December, a display error leaves a message instead of an empty window: ScreenBoundary has to be in main (515.9 →
// 517.2 KiB, budget 517 → 518). Total 2 313.8 KiB; budget 2 313 → 2 315.
// 24 December, weight and deflection (G1 to G3): the lazy weight card, load cases and deflection panel. main stays
// within 518. Total 2 330.0 KiB; budget 2 315 → 2 331.
// Same day, several reinforcements and what each figure is worth (G4 to G6): the lazy solution cards and validity table;
// main reads the contract of the solutions (518.8 KiB, budget 518 → 519). Total 2 340.9 KiB; budget 2 331 → 2 342.
// Review of these screens in the installed app: a case that stays in its plane says so instead of showing rounding.
// Total 2 342.3 KiB; budget 2 342 → 2 344.
// Lot H: main reads the specks a group of bridges takes out and drops undefined request options (519.5 KiB,
// budget 519 → 520). Total 2 343.3 KiB, unchanged budget.
// 24 December, findings of one kind reviewed together: the grouped dialog loads on demand in CuttingReviewDialog
// (5.8 KiB), which takes main from 519.5 to 516.6 KiB. Total 2 346.2 KiB; budget 2 344 → 2 347.
// 25 December, a drawing traced again from its kept image, and two findings named: the choice, its button and the
// contract. Total 2 348.5 KiB; budget 2 347 → 2 349.
// 25 December, photographs of a coupon: the form, the checked thumbnails and the withdrawal, all in the coupon's own
// on-demand chunk, and three operations in the contract. Total 2 356.0 KiB; budget 2 349 → 2 357.
// 25 December, an abandoned entry closes its recovery copies. The two unused menus removed the same day were already
// left out of the bundle. Total 2 357.1 KiB; budget 2 357 → 2 358.
// 25 December, source of each threshold: the list loads on demand (4.2 KiB). Its two operations and their contract take
// main from 520 to 521.1 KiB, budget 520 → 522. Total 2 362.5 KiB; budget 2 358 → 2 363.
// 25 December, roadmap L3: two more chunks on demand cost 2.3 KiB of imports and exports, for 48 KiB less at startup.
// Total 2 364.8 KiB; budget 2 363 → 2 366.
// Same day, a kept composition becomes a project: its button and action. Total 2 366.1 KiB; budget 2 366 → 2 367.
// Same day, a damaged project leads to its recovery from « Mes projets ». Total 2 367.1 KiB; budget 2 367 → 2 368.
// 26 December, roadmap J2: step-by-step series reading and dated workshop-profile proposals in the lazy TrialCoupon
// chunk (+4.7 KiB) plus its two contracts; main stays at 475.6 KiB (< 480). Total 2 372.7 KiB; budget 2 368 → 2 374.
// 26 December, roadmap K1: continuous metal-width map in the lazy LaserZones chunk (+1.4 KiB) and its contract (+0.5 KiB
// in main, 476.1 KiB < 480). Total 2 374.6 KiB; budget 2 374 → 2 376.
// 26 December, roadmap K2: painted polygon zones (lazy paintedStroke + keyboard vertex editor in ProtectedZonesEditor +
// PlanOverlay polygon rendering + PolygonZone Effect contract; main stays under 480 KiB). Total ~2 380 KiB; budget 2 376 → 2 382.
// 31 December, the two lines of development are joined: newer dependencies (effect 4.1.7, React 19.3.1), the light
// graphics mode, the STEP export and the located findings come from main. main 480.7 KiB (480 → 482), Plate3D 77.6 KiB
// (76 → 78), total 2 403.3 KiB (2 382 → 2 405).
const totalBudget = 2405;

const dist = fileURLToPath(new URL('../dist/assets/', import.meta.url));
const failures = [];
let total = 0;
for (const file of readdirSync(dist).filter((name) => name.endsWith('.js'))) {
  const size = statSync(join(dist, file)).size / 1024;
  total += size;
  const chunk = file.replace(/-[A-Za-z0-9_-]{8}\.js$/, '');
  const budget = budgets.find(([name]) => name === chunk)?.[1] ?? defaultBudget;
  if (size > budget) failures.push(`${file}: ${size.toFixed(1)} KiB > ${budget} KiB`);
}
if (total > totalBudget) failures.push(`total JS: ${total.toFixed(1)} KiB > ${totalBudget} KiB`);
console.log(`Bundle JS total: ${total.toFixed(1)} KiB`);
if (failures.length) {
  console.error(failures.join('\n'));
  process.exit(1);
}
