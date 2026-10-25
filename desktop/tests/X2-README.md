# X2 interface regressions

Node logic tests run with `npm --prefix desktop test`. To see individual case
counts on Node 26 (whose isolated runner reports file counts), run:

```sh
node --test --test-isolation=none desktop/tests/{shellModel,workbenchModel,workbench,useProjectActions,useShellCommands,usePanelLayout,useProjectScene,useProjectWorker,findingMarkers,flatnessDisplayLegacy,x2Recipes}.test.mjs
node desktop/node_modules/typescript/bin/tsc --noEmit -p desktop/tests/x2.tsconfig.json
```

`sourceLoader.mjs` handles extensionless TypeScript/TSX imports using Node and the
already installed Vite transformer. It adapts Vite asset URLs/globs and CSS only.
The model fixtures reuse the recorded engine snapshot from `pairedViews`.
Action tests inject `perform`, dialogs and state setters; they do not start a
native worker or write a real project. The five hook extractions keep their
existing behavior and retain React state/subscriptions in the hooks.

Three executable `todo` cases document product defects without changing behavior:

- `useProjectActions`: panel export does not guard a missing or unread revision
  before opening a destination. The UI normally disables the command.
- `useProjectActions`: an individual correction preview bypasses `requireSaved`.
- `FindingMarkers`: finite coordinates outside the panel format are drawn.

Browser recipes require a fresh Vite fixture page. Start the local preview on
port 5180 and open `/tests/<name>.fixture.html`; run its check button or import
`/tests/<name>.browser.mjs` and call the corresponding exported function.
Reload before repeating the lazy-dialog recipe because React caches imports.

| Fixture                    | Export                             | Checks                                                                                                                                        |
| -------------------------- | ---------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| `viewSheet`                | `exerciseViewSheet`                | View titles, projection symbol, title block, vertical B-B, slider, captured SVG download, embedded styles and light/dark SVG/control contrast |
| `platesPreview`            | `exercisePlatesPreview`            | Real WebGL renderer, projected plate bounds at two widths/orientations, saved thickness and caption                                           |
| `journey`                  | `exerciseJourney`                  | Actual App and recorded workshop demo, library → motif with two findings → 3D → sheet → cutting → dossier                                     |
| `workbenchFlatness`        | `exerciseWorkbenchFlatness`        | Automatic opening/closing when a provisional flatness alert changes                                                                           |
| `siteDialog`               | `exerciseSiteDialog`               | Bounds, bracket count, simulated save, reopen, discard, unsaved/read-only blocks                                                              |
| `workshopMeasurementInput` | `exerciseWorkshopMeasurementInput` | Number/units, declared confirmation, invalidation after edit, sheet-format list and simulated save                                            |
| `projectDialogs`           | `exerciseProjectDialogs`           | Real lazy SiteDialog/WorkshopProfile chunks, committed Suspense fallbacks, closing, console errors                                            |

Executed on 25 October 2026 in the Vite preview of the integration branch: siteDialog
(12/12 checks), workshopMeasurementInput (11/11), projectDialogs (10/10), viewSheet
(17/17, light and dark contrast included), workbenchFlatness (5/5). The preview pane
had no WebGL (`GL_VENDOR = Disabled`): platesPreview could not mount its canvas, and
journey stopped at its 3D step; the rest of the journey (library, two markers,
sheet, cutting, dossier) passed when run by hand. Both need a browser with WebGL 2,
which the installed application provides. In a hidden pane `requestAnimationFrame`
does not fire; the harness ticks then need a `MessageChannel` substitute. The journey
uses recorded browser preview data; native import, solver, workshop archive and
quotation-sheet export remain part of installed-app acceptance. All synthetic physical values are
provisional and unconfirmed by Oxymax.
