# Future Chiang Mai · เชียงใหม่แห่งอนาคต

A walkable 3D city that mixes old Lanna temples, brick walls and markets with green towers, sky trains and floating lanterns. Everything is modelled by Python code in Blender and shown in the browser with three.js.

เมือง 3 มิติที่เดินชมได้ในเบราว์เซอร์ ผสมวัดล้านนา กำแพงอิฐ และตลาด เข้ากับตึกสีเขียว รถไฟลอยฟ้า และโคมลอย โมเดลทั้งหมดสร้างด้วยโค้ด Python ใน Blender

![Temple at dusk](docs/temple_dusk.jpg)
![Inside the viharn](docs/viharn.jpg)
![The old town by day](docs/old_town_day.jpg)
![The market street at night](docs/street_night.jpg)
![The underwater city](docs/underwater.jpg)

**Live demo · เปิดดูเว็บ:** https://keng14.github.io/future-chiang-mai/ (ใช้ได้ทั้งคอมพิวเตอร์ แท็บเล็ต และมือถือ; ท่ามือต้องใช้ https ซึ่งลิงก์นี้มี)

## Features · ความสามารถ

- Thai and English; computer, tablet and phone · ภาษาไทยและอังกฤษ ใช้ได้ทั้งคอมพิวเตอร์ แท็บเล็ต และมือถือ
- Day, dusk and night, moving people, cars, boats, drones and lanterns · กลางวัน พลบค่ำ กลางคืน ทุกอย่างเคลื่อนไหว
- Shop, greet people, pray in the temple, ride around the city · ซื้อของ ทักทาย ไหว้พระ นั่งรถชมเมือง
- Hand control through the camera; pictures stay on the device · ควบคุมด้วยท่ามือผ่านกล้อง ภาพไม่ถูกส่งออกจากเครื่อง
- Choice of model detail and picture quality · เลือกความละเอียดโมเดลและคุณภาพภาพได้

## Run the web app · เปิดเว็บ

Needs Node.js 20.11 or newer and an internet connection (three.js, MediaPipe and fonts load from the web).

```
node web/serve.mjs            # http://localhost:5178
node web/serve.mjs --phone    # https address for a phone on the same Wi-Fi
```

The phone version makes its own certificate (needs OpenSSL, which comes with Git for Windows), so the phone shows a warning once.

## Build again · สร้างโมเดลใหม่

Needs Blender 5.3. Make the people first (below): `build.py` and `sea.py` take them from `humans.blend` and `web/assets/folk.glb`.

```
blender -b --python-exit-code 1 -P build.py -- --web    # web/assets
blender -b --python-exit-code 1 -P build.py -- --glb    # chiang_mai_future_v4.blend and .glb
blender -b chiang_mai_future_v4.blend -P promo.py -- --quality print --out promo    # 4K pictures, each camera at its own hour; --quality 2k for 2560 px
blender -b chiang_mai_future_v4.blend --python-exit-code 1 -P sea.py -- --build    # underwater city: chiang_mai_underwater.blend
blender -b chiang_mai_underwater.blend -P sea.py -- --quality print --out promo_sea    # its 4K pictures
blender -b --python-exit-code 1 -P sea.py -- --web    # its web model; run after every build.py -- --web
```

The web models use WebP pictures and Meshopt geometry (`EXT_meshopt_compression`): places keep 18 bits, directions 10. Pictures are 512 wide, and 1024 for the surfaces a visitor stands next to: wrap them in `fine(...)` in `surfaces.py`. Other viewers need a Meshopt decoder to open these files; `--glb` writes a plain one.

The people of both cities, the monk, the market sellers and the divers are made once by `humans.py`. It needs the [MPFB](https://extensions.blender.org/add-ons/mpfb/) add-on and the unpacked [MakeHuman system assets](https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html); bodies, hair, skins and clothes from there are CC0. `PACK` is the unpacked folder, `TMP` an empty one.

```
blender -b --python-exit-code 1 -P humans.py -- --one 0 --pack PACK --tmp TMP    # once for each person, 0 to 14
blender -b --python-exit-code 1 -P humans.py -- --diver --tmp TMP
blender -b --python-exit-code 1 -P humans.py -- --join --library --tmp TMP    # web/assets/folk.glb and humans.blend
```

## Files · ไฟล์

| File | What it does |
|---|---|
| `build.py` | the city |
| `sea.py`, `web/sea.js` | the underwater theme |
| `people.py` | sculpting tools, Buddha and naga |
| `humans.py` | the people: bodies, clothes, movements |
| `surfaces.py` | materials |
| `kit.py` | modelling helpers and `export_web()`, the one place with the .glb export settings |
| `promo.py` | promotional cameras and lighting |
| `web/` | the web app; `ao.js` is the contact shading |
