// Run only inside the disposable Docker build stage.
import {readFileSync,writeFileSync} from 'node:fs';
const path='src/pages/PlannerPage.jsx';
const source=readFileSync(path,'utf8').replaceAll('\r\n','\n');
const demo=source.replace(/  useEffect\(\(\) => \{\n    runAnalysis\(\);[^]*?\n  \}, \[\]\);/,'')
  .replace(/        \{analysis && \(\n          <button[^]*?onClick=\{handleSaveRoute\}[^]*?<\/button>\n        \)\}/,'');
if(demo.includes('onClick={handleSaveRoute}') || demo.includes('    runAnalysis();')) throw Error('Review public planner changes');
writeFileSync(path,demo);
