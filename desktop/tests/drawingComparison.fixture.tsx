import { StrictMode, useState } from 'react';
import { createRoot } from 'react-dom/client';
import ProjectResultsComparison from '../src/ProjectResultsComparison';
import ProposalComparison from '../src/ProposalComparison';
import cuttings from './drawingComparison.fixture.json';
import results from './projectResults.data.json';
import type { Data } from '../src/workbench/types';
import { captureBrowserErrors } from './browserHarness.mjs';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';
import '../src/localProjects.css';

type Scene = 'proposal' | 'same' | 'sizes' | 'conditions';
export const fixtureControl = { errors: captureBrowserErrors(), show: (_scene: Scene) => {} };

/** Cuttings of the real engine; the calculations are recorded ones, the refused conditions are written here. */
function Fixture() {
  const [scene, setScene] = useState<Scene>('proposal');
  fixtureControl.show = setScene;
  async function perform({ operation }: Data): Promise<Data> {
    if (operation === 'compare_cuttings') return structuredClone(scene === 'sizes' ? cuttings.sizes : cuttings.same);
    if (operation === 'project_result_choices') {
      const choices: Data = structuredClone(results.choices);
      choices.projects.forEach((project: Data, i: number) => {
        project.geometry = structuredClone(cuttings.choices.projects[i].geometry);
        project.name = cuttings.choices.projects[i].name;
      });
      return choices;
    }
    const comparison: Data = structuredClone(results.comparison);
    if (scene !== 'conditions') return comparison;
    const reasons = ['Appuis différents', 'Charges différents', 'Unités différents'];
    return {
      ...comparison,
      compatible: false,
      delta_b_minus_a: null,
      normal_peak_delta_mm: null,
      views: null,
      differences: reasons,
      view_reasons: reasons,
      conflicts: [
        { key: 'support', a: 'clamped_perimeter', b: 'clamped_bottom' },
        { key: 'loads.pressure_MPa', a: 0.00001, b: 0.0006 },
        { key: 'units', a: 'mm,N,MPa,s', b: 'm,N,Pa,s' },
      ],
    };
  }
  if (scene === 'proposal') {
    const { panel_width_mm, panel_height_mm, svg } = cuttings.same.sides[0];
    return (
      <ProposalComparison
        proposal={cuttings.proposal as unknown as Data}
        svg={svg}
        width={panel_width_mm}
        height={panel_height_mm}
        panel={1}
        onClose={() => {}}
      />
    );
  }
  return (
    <main style={{ padding: 16 }}>
      <ProjectResultsComparison key={scene} paths={['/recette/a', '/recette/b']} busy={false} perform={perform} />
    </main>
  );
}
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Fixture />
  </StrictMode>,
);
