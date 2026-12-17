"""Render an ordered flight itinerary as a vertical animated satellite globe."""
import argparse
import csv
from functools import lru_cache
from math import acos, atan2, cos, degrees, pi, radians, sin
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, CX, CY, FOCAL = 540, 960, 270, 486, 700

@lru_cache
def font(size, style="bold"):
    return ImageFont.truetype(str(font_path), size)


AIRFRAME=[(0,-50),(5,-44),(8,-26),(9,-12),(45,10),(47,20),(11,9),(10,31),(22,43),(22,49),(5,44),(0,50),(-5,44),(-22,49),(-22,43),(-10,31),(-11,9),(-47,20),(-45,10),(-9,-12),(-8,-26),(-5,-44)]

def vector(lon,lat):
    lam,phi=radians(lon),radians(lat)
    return np.array([cos(phi)*cos(lam),cos(phi)*sin(lam),sin(phi)])

def coordinates(p):
    return degrees(atan2(p[1],p[0])),degrees(np.arcsin(np.clip(p[2],-1,1)))

def ease(t):
    t=max(0,min(1,t))
    return t*t*(3-2*t)

def camera_basis(lon,lat):
    la,ph=radians(lon),radians(lat)
    return np.array([[-sin(la),cos(la),0],[-sin(ph)*cos(la),-sin(ph)*sin(la),cos(ph)],vector(lon,lat)])

def draw_earth(c,distance):
    disc=1-(distance*distance-1)*r2
    good=disc>=0
    root=np.sqrt(np.maximum(disc,0))
    depth=(distance*distance-1)/(distance+root)
    xc,yc,zc=u*depth,v*depth,distance-depth
    x=xc*c[0,0]+yc*c[1,0]+zc*c[2,0]
    y=xc*c[0,1]+yc*c[1,1]+zc*c[2,1]
    z=xc*c[0,2]+yc*c[1,2]+zc*c[2,2]
    row=(np.arccos(np.clip(z,-1,1))*earth.shape[0]/pi).astype(np.int32).clip(0,earth.shape[0]-1)
    col=((np.arctan2(y,x)/ (2*pi)+.5)*earth.shape[1]).astype(np.int32)%earth.shape[1]
    raw=earth[row,col].astype(np.float32)
    # Lift the blue water on the satellite texture while keeping land and terrain shading.
    ocean=np.clip((36-raw[:,:,0])/29,0,1)*np.clip((raw[:,:,2]-raw[:,:,0]+6)/19,0,1)
    raw += ocean[:,:,None]*np.array([7,43,76],dtype=np.float32)
    light=np.clip(.54+.42*zc-.25*xc+.25*yc,.34,1.08)
    limb=(1-np.clip(root,0,1))**6
    rgb=raw*light[:,:,None]*np.array([.96,1.00,1.14],dtype=np.float32)+limb[:,:,None]*np.array([22,61,102],dtype=np.float32)
    canvas=space.copy()
    canvas[good]=np.minimum(rgb[good],255).astype(np.uint8)
    outside=(~good)&(disc>-.10)
    if np.any(outside):
        strength=(np.maximum(0, 1+disc[outside]/.10)**2)*.80
        canvas[outside]=np.minimum(255,canvas[outside]+strength[:,None]*np.array([20,64,115])).astype(np.uint8)
    return Image.fromarray(canvas)

def project(points, c, distance):
    p=np.atleast_2d(points)@c.T
    z=p[:,2]
    scale=FOCAL/(distance-z)
    xy=np.stack((CX+p[:,0]*scale,CY-p[:,1]*scale),axis=-1)
    return [tuple(position) if altitude>1/distance else None for position,altitude in zip(xy,z)]

def line_runs(points):
    result=[]; current=[]
    for p in points:
        if p is None:
            if len(current)>1:
                result.append(current)
            current=[]
        elif abs(p[0])<5000 and abs(p[1])<5000:
            current.append(p)
    if len(current)>1:
        result.append(current)
    return result

def draw_plane(img, center, heading, scale):
    c,s=cos(heading),sin(heading)
    def pt(x,y):
        return (center[0]+scale*(x*c-y*s),center[1]+scale*(x*s+y*c))
    shadow=Image.new('RGBA',img.size)
    sd=ImageDraw.Draw(shadow)
    sd.polygon([(x+6,y+10) for x,y in [pt(*p) for p in AIRFRAME]],fill=(0,4,14,200))
    img.paste(shadow,(0,0),shadow)
    d=ImageDraw.Draw(img)
    d.polygon([pt(*p) for p in AIRFRAME],fill='#f1f7ff',outline='#627c99',width=2)
    d.polygon([pt(*p) for p in [(8,-9),(44,11),(46,19),(10,8)]],fill='#a5b7ca')
    d.polygon([pt(*p) for p in [(0,-45),(6,-17),(7,29),(0,45)]],fill='#ccdeee')
    d.line([pt(-4,-32),pt(0,-35),pt(4,-32)],fill='#172c46',width=2)
    d.line([pt(-42,10),pt(-46,16)],fill='#ff8787',width=3)
    d.line([pt(42,10),pt(46,16)],fill='#7ee4d5',width=3)

def title(d,text,where,size,style='bold',fill='white'):
    d.text(where,text,font=font(size,style),fill=fill,anchor='mm',stroke_width=2,stroke_fill='#09121e')

def setup_globe(texture):
    global earth, u, v, r2, space
    with Image.open(texture) as source:
        if abs(source.width / source.height - 2) > .08:
            raise ValueError("Use a 2:1 equirectangular Earth texture.")
        earth = np.asarray(source.convert("RGB").resize((8640, 4320), Image.Resampling.BICUBIC))
    yy, xx = np.ogrid[:H, :W]
    u = ((xx - CX) / FOCAL).astype(np.float32)
    v = ((CY - yy) / FOCAL).astype(np.float32)
    r2 = u * u + v * v
    space = np.broadcast_to(np.array([3, 8, 19], dtype=np.uint8), (H, W, 3)).copy()

def read_rows(path):
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))

def load_legs(args):
    airports = {
        row["iata_code"].strip().upper(): row for row in read_rows(args.airports)
        if row.get("iata_code") and row.get("type", "") != "closed"
    }
    countries = {row["code"].strip().upper(): row["name"] for row in read_rows(args.countries)}
    legs = []
    seen = set()
    for index, row in enumerate(read_rows(args.routes), start=2):
        origin, destination = (row[key].strip().upper() for key in ("origin", "destination"))
        if origin == destination:
            raise ValueError(f"Row {index}: origin and destination must differ.")
        names, locations = [], []
        for code in (origin, destination):
            airport = airports.get(code)
            if not airport:
                raise ValueError(f"Row {index}: airport {code!r} is missing.")
            country = airport["iso_country"].strip().upper()
            if country not in countries or len(country) != 2 or not country.isascii() or not country.isalpha():
                raise ValueError(f"Row {index}: missing or invalid country code for {code}.")
            names.append((countries[country], country))
            locations.append(vector(float(airport["longitude_deg"]), float(airport["latitude_deg"])))
        start, end = locations
        angle = acos(float(np.clip(start @ end, -1, 1)))
        if angle < 1e-6 or pi-angle < 1e-6:
            raise ValueError(f"Row {index}: coincident or antipodal airports are unsupported.")
        q = np.linspace(0, 1, 101)[:, None]
        route = (np.sin((1-q)*angle)*start + np.sin(q*angle)*end) / sin(angle)
        seconds = (1.30 if destination not in seen else .94) + min(1.3, angle*.92)
        legs.append((tuple(sorted((origin, destination))), names, route, angle, seconds))
        seen.update((origin, destination))
    if not legs:
        raise ValueError("Provide at least one flight leg.")
    return legs

@lru_cache
def flag(code):
    letters = "".join(chr(0x1F1E6 + ord(letter) - ord("A")) for letter in code)
    tile = Image.new("RGBA", (180, 140))
    ImageDraw.Draw(tile).text((0,0), letters, font=emoji, embedded_color=True)
    bounds = tile.getbbox()
    if not bounds:
        raise ValueError(f"The emoji font could not render the flag for {code}.")
    tile = tile.crop(bounds)
    tile.thumbnail((53, 34), Image.Resampling.LANCZOS)
    return tile

def country_label(img, name_and_code, y=205):
    name, code = name_and_code
    icon = flag(code)
    draw = ImageDraw.Draw(img)
    size = 34
    while draw.textlength(name.upper(), font=font(size)) > W - icon.width - 80:
        size -= 1
    span = draw.textlength(name.upper(), font=font(size))
    x = round((W-span-icon.width-12)/2)
    img.paste(icon, (x, round(y-icon.height/2)), icon)
    title(draw, name.upper(), (x+icon.width+12+span/2, y), size)

def draw_paths(draw, routes, basis, distance, active=False):
    for route in routes:
        for run in line_runs(project(route, basis, distance)):
            draw.line(run, fill="#123e83", width=10 if active else 5, joint="curve")
            draw.line(run, fill="#57ceff" if active else "#38a7ed", width=5 if active else 2, joint="curve")

def frame_image(leg, progress, previous, heading, phase="leg"):
    _, countries, route, angle, _ = leg
    q = ease(progress/.88)
    i = round(q*100)
    lon, lat = coordinates(.57*route[i]+.43*route[min(100,i+9)])
    mid = sin(pi*q)
    distance = 1.09 + (.26 + min(2, angle*1.5))*mid**1.3
    roll = radians(10*sin(2*pi*q)*min(1, angle/.48))
    if phase == "opening":
        q0 = ease(progress)
        distance = 4.6+(1.09-4.6)*q0
        lon -= 47*(1-q0)
        lat += 12*(1-q0)
    elif phase == "closing":
        distance = 1.09 + 3.07*ease(progress*2.7)
        lon -= 157*ease((progress-.25)/.75)
        lat += 16*ease(progress)
    else:
        lon += 7*min(1,angle/.5)*mid
        lat += 2-7*min(1,angle)*mid
    basis = camera_basis(lon, lat)
    right, up = basis[:2].copy()
    basis[0] = right*cos(roll)-up*sin(roll)
    basis[1] = right*sin(roll)+up*cos(roll)
    img = draw_earth(basis, distance)
    draw = ImageDraw.Draw(img)
    draw_paths(draw, previous, basis, distance)
    if phase != "closing":
        draw_paths(draw, (route[:i+1],), basis, distance, active=True)
        for xy in project(route[[0,100]], basis, distance):
            if xy:
                x,y=xy
                draw.ellipse((x-6,y-6,x+6,y+6), fill="#1d9cf2", outline="#c3e5ff", width=2)
        behind, current, ahead = project(route[[max(0,i-2),i,min(100,i+2)]], basis, distance)
        if all((behind,current,ahead)):
            tilt = atan2(ahead[1]-behind[1],ahead[0]-behind[0])+pi/2
            draw_plane(img,current,tilt,.68)
    if phase == "leg":
        country_label(img, countries[q > .35])
    else:
        size = 39
        while draw.textlength(heading, font=font(size))>W-66:
            size-=1
        title(draw, heading, (CX,165),size)
    return img

def render(args, legs):
    command = [shutil.which("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
               "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{W}x{H}",
               "-framerate", str(args.fps), "-i", "-", "-an", "-map_metadata", "-1",
               "-vf", f"scale={args.width}:{args.width*16//9}:flags=lanczos",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
               "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    seen_routes = {}
    with tempfile.TemporaryDirectory(prefix="travel-globe-", dir=args.output.parent) as scratch:
        encoded = Path(scratch)/"render.mp4"
        with subprocess.Popen(command+[str(encoded)], stdin=subprocess.PIPE) as ffmpeg:
            def segment(leg, seconds, phase):
                count = max(2, round(seconds*args.fps))
                for n in range(count):
                    frame = frame_image(leg,n/(count-1),seen_routes.values(),args.title,phase)
                    ffmpeg.stdin.write(frame.tobytes())
            segment(legs[0],1.35,"opening")
            for leg in legs:
                segment(leg,leg[4]/args.speed,"leg")
                seen_routes.setdefault(leg[0],leg[2][::2])
            segment(legs[-1],3.0,"closing")
            ffmpeg.stdin.close()
            if ffmpeg.wait():
                raise RuntimeError("FFmpeg could not encode the recap.")
        encoded.replace(args.output)

def main():
    global font_path, emoji
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("routes","airports","countries","earth","output"):
        parser.add_argument("--"+option,type=Path,required=True)
    parser.add_argument("--title",default="TRAVEL RECAP")
    parser.add_argument("--width",type=int,choices=(540,720,1080),default=1080)
    parser.add_argument("--fps",type=int,choices=(24,30),default=24)
    parser.add_argument("--speed",type=float,default=1)
    parser.add_argument("--font",type=Path,default=Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
    parser.add_argument("--emoji-font",type=Path,default=Path("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"))
    args = parser.parse_args()
    if not shutil.which("ffmpeg"):
        parser.error("Install FFmpeg with libx264 support.")
    if not .25 <= args.speed <= 4:
        parser.error("--speed must be between .25 and 4.")
    if args.output.suffix.lower()!=".mp4":
        parser.error("--output must use the .mp4 extension.")
    if args.output.resolve() in {p.resolve() for p in (args.routes,args.airports,args.countries,args.earth)}:
        parser.error("Choose a separate output path.")
    try:
        font_path = args.font
        font(24)
        emoji = ImageFont.truetype(str(args.emoji_font),109)
        legs = load_legs(args)
        setup_globe(args.earth)
        render(args,legs)
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Rendered {len(legs)} flight legs to {args.output}")

if __name__ == "__main__":
    main()
