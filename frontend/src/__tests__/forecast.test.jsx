import {it, expect} from 'vitest';
import {computeDynamicMaxDomain} from '../components/planner/VisibilityChart';
import {istInputToUtcIso} from '../utils/istTime';
it('keeps high visibility above 4000 m in range',()=>{
 expect(computeDynamicMaxDomain([null,4740,5920])).toBeGreaterThan(5920);
});
it('converts an IST departure without relying on browser timezone',()=>{
 expect(istInputToUtcIso('2026-12-18T06:00')).toBe('2026-12-18T00:30:00.000Z');
});
