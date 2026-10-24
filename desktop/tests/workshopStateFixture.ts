import { enableNumericWorkshop, type WorkshopState } from '../src/workshopForm';
import initial from './workshop.fixture.json';
/** Synthetic profile for UI checks; no Oxymax value is confirmed. */
export function workshopStateFixture(): WorkshopState {
  const profile = enableNumericWorkshop(structuredClone(initial.profile) as WorkshopState['profile']);
  profile.name = 'Provisional regression workshop';
  return { ...initial, profile, etag: 'a'.repeat(64) } as WorkshopState;
}
