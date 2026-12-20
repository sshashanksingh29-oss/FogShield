"""Temporary, unverified community feed for the single-process Render demo."""
import asyncio
import io
import json
import math
import secrets
import time
from datetime import datetime, timezone
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool
from PIL import Image, ImageOps

router = APIRouter(prefix="/api/hazards")
reports, photos, attempts = {}, {}, {}
MAX = 5 * 1024 * 1024
TYPES = {"image/jpeg":"JPEG","image/png":"PNG","image/webp":"WEBP"}
uploads = asyncio.Semaphore(1)

def prune():
    now = time.monotonic()
    for store in (reports, photos):
        for key, record in list(store.items()):
            if record[0] <= now:
                del store[key]
    for key, record in list(attempts.items()):
        if record[0] <= now:
            del attempts[key]

def error(message, code=400):
    return JSONResponse({"error":message},code)

async def read(request,limit):
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>limit:
            raise ValueError
        raw.extend(chunk)
    return raw

async def payload(request):
    prune()
    if request.headers.get("content-type","").split(";")[0]!="application/json":
        return None
    key = request.client.host if request.client else "unknown"
    if key not in attempts and len(attempts)>=1024:
        return None
    counter = attempts.setdefault(key,[time.monotonic()+60,0])
    counter[1]+=1
    if counter[1]>16:
        return None
    try:
        data=json.loads(await read(request,4096))
        if isinstance(data,dict):
            return data
    except (ValueError, RecursionError):
        pass

@router.get("")
async def feed():
    prune()
    return JSONResponse({"hazards":[r[1] for r in reversed(reports.values())]},
                        headers={"Cache-Control":"no-store"})

@router.post("/upload-url")
async def reserve(request:Request):
    data=await payload(request)
    if not data or str(data.get("contentType")) not in TYPES or type(data.get("sizeBytes"))!=int or not 0<data["sizeBytes"]<=MAX:
        return error("Use a JPEG, PNG or WebP up to 5 MB, or retry in one minute.")
    if len(photos)>=72:
        return error("Photo storage is full. Submit without a photo.",429)
    key=secrets.token_urlsafe(24)
    photos[key]=(time.monotonic()+180,data["contentType"],data["sizeBytes"],None)
    return {"imageKey":key,"uploadUrl":"/api/hazards/upload/"+key}

def thumbnail(raw,mime):
    with Image.open(io.BytesIO(raw),formats=[TYPES[mime]]) as im:
        if im.width*im.height>16000000 or getattr(im,"is_animated",False):
            raise ValueError
        im.thumbnail((800,800))
        image=ImageOps.exif_transpose(im).convert("RGB")
        image.info.clear()
        buf=io.BytesIO()
        image.save(buf,"JPEG",quality=78)
        if buf.tell()>512000:
            raise ValueError
        return buf.getvalue()

@router.put("/upload/{key}")
async def upload(key:str,request:Request):
    prune()
    item=photos.get(key)
    if not item or item[3] is not None or request.headers.get("content-type")!=item[1]:
        return error("Invalid photo slot.")
    if uploads.locked():
        return error("Please retry shortly.",429)
    async with uploads:
        try:
            raw=await asyncio.wait_for(read(request,item[2]),30)
            if len(raw)!=item[2]:
                raise ValueError
            jpg=await run_in_threadpool(thumbnail,raw,item[1])
        except (ValueError,TimeoutError,OSError,Image.DecompressionBombError,SyntaxError,OverflowError):
            photos.pop(key,None)
            return error("Invalid or oversized photo.")
        photos[key]=(time.monotonic()+180,item[1],item[2],jpg)
        return Response(status_code=204)

@router.post("")
async def create(request:Request):
    data=await payload(request)
    if not data:
        return error("Check your report or retry in one minute.")
    kind,level,desc=[data.get(k) for k in ("hazardType","severity","description")]
    if kind not in ('DENSE_FOG', 'ACCIDENT', 'ROADWORK', 'POTHOLE', 'WATERLOGGING', 'ROAD_CLOSED', 'LOW_VISIBILITY_INCIDENT', 'SMOKE_DUST', 'BREAKDOWN', 'ANIMALS', 'DEBRIS', 'SLIPPERY', 'TRAFFIC', 'SIGNAL_OUT', 'OTHER') or level not in ("HIGH","MEDIUM","LOW"):
        return error("Select a hazard and severity.")
    if not isinstance(desc,str) or not 1<=len(desc.strip())<=250 or any(0xd800<=ord(c)<=0xdfff for c in desc):
        return error("Describe the hazard in 1–250 characters.")
    for field,limit in (("lat",90),("lng",180)):
        n=data.get(field)
        if type(n) not in (int,float) or not -limit<=n<=limit:
            return error("Check the coordinates.")
    key=data.get("imageKey")
    if key is not None and (not isinstance(key,str) or key not in photos or not photos[key][3]):
        return error("Please attach the photo again.")
    ident=secrets.token_urlsafe(16)
    row=dict(hazardId=ident,createdAt=datetime.now(timezone.utc).isoformat(),
             hazardType=kind,severity=level,description=desc.strip(),
             lat=round(data["lat"],3),lng=round(data["lng"],3),
             imageUrl="/api/hazards/photo/"+ident if key else None)
    if len(reports)>=60:
        del reports[next(iter(reports))]
    reports[ident]=(time.monotonic()+21600,row,photos.pop(key)[3] if key else None)
    return {"hazard":row}

@router.get("/photo/{ident}")
async def photo(ident:str):
    prune()
    item=reports.get(ident)
    if not item or not item[2]:
        return Response(status_code=404)
    return Response(item[2],media_type="image/jpeg",headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})
