import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {createRequire} from 'node:module';
const root=path.resolve(process.argv[2] || fileURLToPath(new URL('./frontend/', import.meta.url)));
const require=createRequire(path.join(root,'package.json'));
const {createServer}=await import(pathToFileURL(path.join(path.dirname(require.resolve('vite/package.json')),'dist/node/index.js')));
process.chdir(root);
process.env.VITE_API_BASE_URL='/api';
// Same local catalogue as the SAM demo, served independently of the planner.
const cities=[
  {
    "placeId": "mock-del",
    "label": "New Delhi, Delhi",
    "lat": 28.6139,
    "lng": 77.209
  },
  {
    "placeId": "mock-noi",
    "label": "Noida, Uttar Pradesh",
    "lat": 28.5355,
    "lng": 77.391
  },
  {
    "placeId": "mock-agr",
    "label": "Agra, Uttar Pradesh",
    "lat": 27.1767,
    "lng": 78.0081
  },
  {
    "placeId": "mock-mtr",
    "label": "Mathura, Uttar Pradesh",
    "lat": 27.4924,
    "lng": 77.6737
  },
  {
    "placeId": "mock-chd",
    "label": "Chandigarh, Chandigarh",
    "lat": 30.7333,
    "lng": 76.7794
  },
  {
    "placeId": "mock-amb",
    "label": "Ambala, Haryana",
    "lat": 30.3782,
    "lng": 76.7767
  },
  {
    "placeId": "mock-knl",
    "label": "Karnal, Haryana",
    "lat": 29.6857,
    "lng": 76.9905
  },
  {
    "placeId": "mock-pnp",
    "label": "Panipat, Haryana",
    "lat": 29.3909,
    "lng": 76.9635
  },
  {
    "placeId": "mock-lko",
    "label": "Lucknow, Uttar Pradesh",
    "lat": 26.8467,
    "lng": 80.9462
  },
  {
    "placeId": "mock-knp",
    "label": "Kanpur, Uttar Pradesh",
    "lat": 26.4499,
    "lng": 80.3319
  },
  {
    "placeId": "mock-vns",
    "label": "Varanasi, Uttar Pradesh",
    "lat": 25.3176,
    "lng": 82.9739
  },
  {
    "placeId": "mock-pry",
    "label": "Prayagraj, Uttar Pradesh",
    "lat": 25.4358,
    "lng": 81.8463
  },
  {
    "placeId": "mock-gkp",
    "label": "Gorakhpur, Uttar Pradesh",
    "lat": 26.7606,
    "lng": 83.3732
  },
  {
    "placeId": "mock-jpr",
    "label": "Jaipur, Rajasthan",
    "lat": 26.9124,
    "lng": 75.7873
  },
  {
    "placeId": "mock-ggn",
    "label": "Gurugram, Haryana",
    "lat": 28.4595,
    "lng": 77.0266
  },
  {
    "placeId": "mock-mrt",
    "label": "Meerut, Uttar Pradesh",
    "lat": 28.9845,
    "lng": 77.7064
  },
  {
    "placeId": "mock-har",
    "label": "Haridwar, Uttarakhand",
    "lat": 29.9457,
    "lng": 78.1642
  }
];
const localSearch={
  name:'fogshield-local-cities',
  configureServer(server) {
    server.middlewares.use((req,res,next)=>{
      if(req.method!=='GET'||req.url.split('?')[0]!=='/api/locations/search') return next();
      const params=new URL(req.url,'http://127.0.0.1').searchParams;
      const q=(params.get('q')||'').trim().toLowerCase();
      const limit=Math.min(15,Math.max(1,Number.parseInt(params.get('limit')??'8',10)||8));
      const places=cities.filter(p=>p.label.toLowerCase().includes(q))
        .slice(0,limit).map(p=>({...p,isMockPlace:true}));
      res.writeHead(200,{'Content-Type':'application/json','X-FogShield-Search':'local-catalogue'});
      res.end(JSON.stringify({places}));
    });
  }
};
const server=await createServer({root, plugins:[localSearch], cacheDir:'node_modules/.vite-cities',
  server:{host:'127.0.0.1',port:5175,strictPort:true,proxy:{
    '^/api/(routes/analyze|sam-demo)([?]|$)':{
      target:'http://127.0.0.1:3000',changeOrigin:true,
      configure(proxy){proxy.on('proxyReq',(_,req)=>console.log('SAM local',req.method,req.url.split('?')[0]));}
    },
    '/api':{target:'http://127.0.0.1:8000',changeOrigin:true}
  }}});
await server.listen();
server.printUrls();
