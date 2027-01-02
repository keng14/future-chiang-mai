// Walkable Chiang Mai. Units are metres, y is up; Blender (x, y, z) is three.js (x, z, -y).
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { MeshBVH } from 'three-mesh-bvh';

import { sound, startSound, setSound, bell, coin, blow, mix } from './sound.js';
import { AOPass } from './ao.js';
import { flood, seaFog, seaLook, seaSky, seaWater, seaLife, CAUSTICS, POLYPS, ALGAE } from './sea.js';

const $ = id => document.getElementById(id);
const V = (x, y, z) => new THREE.Vector3(x, y, z);
const { clamp, lerp, smoothstep } = THREE.MathUtils;
const rnd = (a, b) => a + Math.random() * (b - a);
const TAU = Math.PI * 2;

// ---------- words, in both languages ----------
const WORDS = {
  th: {
    sound: 'เสียง', greet: 'ทักทาย', shop: 'ดูของขาย', pray: 'ไหว้พระ', wallet: n => `เงินจำลอง ${n} บาท`, bag: b => 'ในถุง: ' + b, empty: 'ยังไม่ได้ซื้ออะไร', poor: 'เงินไม่พอ', baht: n => n + ' บาท',
    thanks: ['ขอบคุณค่ะ', 'แวะมาใหม่นะคะ', 'อร่อยแน่นอนค่ะ'], bless: 'ขอพร', offered: 'ถวายพวงมาลัยแล้ว ',
    blessings: ['ขอให้สุขภาพแข็งแรง และเดินทางปลอดภัย', 'ขอให้ครอบครัวร่มเย็นเป็นสุข', 'ขอให้ใจสงบ และทำงานสำเร็จตามตั้งใจ'],
    stalls: [['ผลไม้และดอกไม้', ['ลำไย', 40], ['สตรอว์เบอร์รี', 50], ['มะม่วง', 35], ['พวงมาลัย', 20]], ['ผ้าทอล้านนา', ['ผ้าซิ่น', 250], ['เสื้อหม้อห้อม', 180], ['ผ้าพันคอ', 120], ['ร่มกระดาษ', 150]], ['งานฝีมือ', ['กระเป๋าปัก', 160], ['ช้างไม้แกะสลัก', 140], ['กำไลเงิน', 220], ['พวงมาลัย', 20]], ['รถเข็นอาหาร', ['ข้าวซอย', 50], ['ไส้อั่ว', 40], ['ข้าวเหนียวมะม่วง', 60], ['ชาไทย', 30]], ['เรือก๋วยเตี๋ยว', ['ก๋วยเตี๋ยวเรือ', 45], ['ขนมครก', 25], ['หมูปิ้ง', 30], ['กาแฟโบราณ', 25]], ['เรือผักผลไม้', ['มะพร้าวน้ำหอม', 35], ['ส้มโอ', 45], ['กล้วยน้ำว้า', 20], ['ผักสด', 25]], ['เรือดอกไม้และงานสาน', ['ดอกบัว', 20], ['พวงมาลัย', 20], ['งอบสาน', 90], ['ตะกร้าหวาย', 130]]],
    sell: 'ขาย ', earn: n => `รับ ${n} บาท`, trade: ' · ของจากตลาดบกขายที่นี่ได้ราคาดี', round: 'เดินจงกรมรอบโบสถ์', climb: 'เดินขึ้นบันไดนาค', ownWay: ' · กดเดินเพื่อหยุด',
    paces: ['ขวาย่างหนอ', 'ซ้ายย่างหนอ'], lap: p => `รอบโบสถ์ ${p}%`, rounded: ['ครบหนึ่งรอบแล้ว', 'เดินเวียนขวาครบหนึ่งรอบ ใจสงบขึ้นทีละก้าว จะเดินต่ออีกรอบหรือเข้าไปไหว้พระในวิหารก็ได้'],
    stair: (n, all) => `ขั้นที่ ${n} จาก ${all}`, summit: ['ถึงพระธาตุแล้ว', 'เดินขึ้นบันไดนาคครบทุกขั้นแล้ว เจดีย์ทองอยู่ตรงหน้า หันกลับไปจะเห็นเมืองทั้งเมือง'],
    tour: [[-90, 'คูเมืองทางซ้ายล้อมเมืองเก่าทั้งสี่ด้าน มีเรือนั่งชมเมืองได้'], [-22, 'มองข้ามกำแพงเข้าไป จะเห็นเจดีย์ทองกับวิหารหลังคาซ้อนชั้น'], [18, 'ลึกเข้าไปคือเจดีย์อิฐโบราณที่ยอดหักไป'], [56, 'ย่านถนนคนเดิน ลงไปชิมข้าวซอยกับไส้อั่วได้'], [92, 'ประตูเมือง ลานด้านหน้าใช้จัดตลาดและงานเทศกาล'], [190, 'หอคอยสวนแนวตั้งของเมืองใหม่ เดี๋ยวเรากลับรถแล้วชมอีกฝั่งครับ']],
    menu: 'เมนู', autohide: 'ซ่อนเมนูอัตโนมัติ', people: 'คน', lanterns: 'โคมลอย', cars: 'รถ', hand: 'ควบคุมด้วยท่ามือ', goHand: 'เข้าเมืองด้วยท่ามือ', handWhere: 'ท่ามือใช้กล้องได้เมื่อเปิดเว็บนี้โดยตรงผ่าน https ในหน้านี้กล้องถูกปิดไว้',
    mist: 'หมอก', mists: ['ปิด', 'บาง', 'ปกติ', 'หนา'], detail: 'ความละเอียดโมเดล', details: ['ต่ำ', 'กลาง', 'สูง'], picture: 'คุณภาพภาพ', pictures: ['อัตโนมัติ', 'ต่ำ', 'กลาง', 'สูง', 'สูงสุด'], private: 'ใช้กล้องหน้า ภาพประมวลผลในเครื่องนี้ ไม่ถูกส่งออก',
    handLoad: 'กำลังเปิดกล้อง…', handOff: 'เปิดกล้องไม่ได้ ตรวจสิทธิ์กล้องของเบราว์เซอร์', handNet: 'โหลดตัวอ่านท่ามือไม่ได้ ตรวจอินเทอร์เน็ต', handNone: 'ยกมือให้กล้องเห็น',
    signs: { Pointing_Up: ['ชี้นิ้วขึ้น', 'เดินหน้า เอียงมือเพื่อเลี้ยว'], Thumb_Down: ['นิ้วโป้งลง', 'ถอยหลัง'], Open_Palm: ['แบมือ', 'เลื่อนเป้า ไปสุดขอบเพื่อหันมอง'], Closed_Fist: ['กำมือ', 'เลือกสิ่งที่เป้าชี้'], Zoom_In: ['กางโป้งกับชี้', 'ซูมเข้า'], Zoom_Out: ['จีบโป้งกับชี้', 'ซูมออก'], Thumb_Up: ['นิ้วโป้งขึ้น', 'โต้ตอบ ขึ้นหรือลงรถ'], Victory: ['ชูสองนิ้ว', 'ปล่อยโคม'], ILoveYou: ['ท่ารักนะ', 'บิน'] },
    pickTheme: 'เลือกโลกที่จะเข้าไป', city: 'เชียงใหม่แห่งอนาคต', citySub: 'วัดทอง ตลาด โคมลอย และหอคอยสวน', under: 'เชียงใหม่โลกใต้น้ำ', underSub: 'อุโมงค์แก้ว ปะการัง และเรือดำน้ำ', langBack: 'เปลี่ยนภาษา',
    title: 'เชียงใหม่แห่งอนาคต', view: 'เมืองสามมิติ ลากเพื่อมองรอบ ๆ', places: 'ไปยังสถานที่', help: 'วิธีใช้ เปลี่ยนธีม ภาษา', full: 'เต็มจอ', close: 'ปิด', loading: 'กำลังโหลดเมือง',
    lantern: 'ปล่อยโคม', fly: 'โหมดบิน', time: 'เวลา', day: 'กลางวัน', dusk: 'พลบค่ำ', night: 'กลางคืน', auto: 'ให้เวลาเดินเอง',
    keys: 'W A S D เดิน · ลากเมาส์มองรอบ · Shift วิ่ง · E โต้ตอบ', how: 'วิธีใช้', back: 'เปลี่ยนธีมหรือภาษา', go: 'เข้าเมือง', load: p => `กำลังโหลด ${p}%`, build: 'กำลังสร้างเมือง…',
    fail: 'โหลดไม่สำเร็จ ลองเปิดหน้าใหม่อีกครั้ง', nogl: 'เบราว์เซอร์นี้แสดงภาพสามมิติไม่ได้ ลองอัปเดตหรือใช้ Chrome, Edge, Safari รุ่นใหม่',
    ride: n => 'นั่ง' + n, leave: n => 'ลงจาก' + n, read: n => 'อ่านเรื่อง' + n,
    pc: [['W A S D', 'เดิน (กด Shift เพื่อวิ่ง)'], ['ลากเมาส์', 'มองรอบตัว'], ['E', 'ซื้อของ ทักทาย ไหว้พระ ขึ้นรถ'], ['คลิกคน', 'ทักทาย'], ['L / F', 'ปล่อยโคม / บิน'], ['ปุ่มด้านบน', 'ไปสถานที่ต่าง ๆ ทันที'], ['ล้อเมาส์', 'ซูม'], ['เมนู', 'เปิดปิดคน โคม รถ และท่ามือ']],
    touch: [['วงกลมซ้าย', 'ดันเพื่อเดิน ดันสุดเพื่อวิ่ง'], ['ลากบนจอ', 'มองรอบตัว'], ['แตะคน', 'ทักทาย'], ['ปุ่มด้านบน', 'ไปสถานที่หรือขึ้นยานพาหนะ'], ['ปุ่มขวา', 'ปล่อยโคม บิน ลงจากรถ'], ['ถ่างสองนิ้ว', 'ซูม'], ['เมนู', 'เปิดปิดคน โคม รถ']],
    spots: [['ประตูเมือง', 'ประตูและกำแพงเมือง', 'กำแพงอิฐและประตูไม้ที่ได้แรงบันดาลใจจากประตูท่าแพ ลานด้านหน้าเป็นพื้นที่จัดตลาดและงานเทศกาล'],
      ['ถนนคนเดิน', 'ถนนคนเดิน', 'แผงอาหาร ผ้าทอ และงานฝีมือเรียงยาวริมถนน รถจะหยุดให้หากคุณยืนขวางทาง ลองทักทายคนที่เดินผ่านดูได้'],
      ['วัดกลางเมือง', 'เจดีย์ทองและวิหารล้านนา', 'เจดีย์ฐานย่อมุมหุ้มทอง ล้อมด้วยวิหารหลังคาซ้อนชั้นแบบล้านนา มีนาคเฝ้าบันไดและช่อฟ้าที่ปลายจั่ว'],
      ['เจดีย์อิฐ', 'เจดีย์อิฐโบราณ', 'ได้แรงบันดาลใจจากเจดีย์หลวง ซึ่งส่วนยอดพังทลายลงจากแผ่นดินไหวในอดีต จึงเห็นเป็นยอดหักอย่างทุกวันนี้'],
      ['ดาดฟ้า', 'ระเบียงลอยฟ้า', 'สวนดาดฟ้ามองเห็นเมืองเก่าทั้งเมือง หอคอยสวนแนวตั้ง และเจดีย์บนดอย'],
      ['เข้าวิหาร', 'วิหารและพระประธาน', 'ถอดรองเท้าก่อนขึ้นบันได เดินเข้าไปด้านในสุดเพื่อไหว้พระประธาน'],
      ['ดอยสุเทพ', 'วัดบนดอย', 'เจดีย์ทองบนลานหินกว้าง ได้แรงบันดาลใจจากพระธาตุดอยสุเทพ มีบันไดนาคทอดยาวจากลานวัดลงไปถึงตัวเมือง'],
      ['วิวจากดอย', 'มองเมืองจากบนดอย', 'มองจากเหนือบันไดนาคหน้าลานวัด เห็นเมืองเก่า หอคอยสวนแนวตั้ง และย่านเมืองรอบนอก'],
      ['ทุ่งนา', 'ทุ่งนาและวัดนอกเมือง', 'นาข้าวเขียวและเหลืองทางใต้ของเมือง มีกระท่อมกลางนา กองฟาง ควาย และวัดเล็ก ๆ ของหมู่บ้าน'],
      ['แม่น้ำ', 'แม่น้ำและสะพาน', 'แม่น้ำทางตะวันออกของเมือง ได้แรงบันดาลใจจากแม่น้ำปิง มีสะพานข้ามและเรือจอดริมตลิ่ง'],
      ['ตลาดน้ำ', 'ตลาดน้ำคูเมือง', 'คุณอยู่บนเรือแล้ว ปิดป้ายนี้เรือจะล่องช้า ๆ ผ่านเรือพ่อค้าแม่ค้า เข้าใกล้ลำไหนให้กดดูของขาย เรือจะจอดรอ ซื้อของหรือขายของในถุงก็ได้'],
      ['เดินจงกรม', 'เดินจงกรมรอบโบสถ์', 'ทางหินรอบวิหารสำหรับเดินช้า ๆ โดยให้โบสถ์อยู่ทางขวามือ ร่วมเดินกับพระและผู้ปฏิบัติธรรมได้'],
      ['ขึ้นพระธาตุ', 'บันไดนาคขึ้นดอยสุเทพ', 'บันไดยาวขนาบด้วยพญานาคสองข้าง เดินขึ้นเองหรือกดให้พาเดินก็ได้ ถึงยอดแล้วจะเจอเจดีย์ทอง']],
    boat: 'เรือ', tuk: 'รถตุ๊กตุ๊ก', red: 'รถสี่ล้อแดง', tram: 'รถราง', train: 'รถไฟฟ้า', taxi: 'แท็กซี่อากาศ',
    sea: {
      title: 'เชียงใหม่โลกใต้น้ำ', view: 'เมืองใต้น้ำสามมิติ ลากเพื่อมองรอบ ๆ', lantern: 'เป่าฟองอากาศ', fly: 'ว่ายน้ำ', go: 'ดำลงสู่เมือง', build: 'กำลังสร้างเมืองใต้น้ำ…', goHand: 'ดำลงด้วยท่ามือ', sub: 'เรือดำน้ำ',
      keys: 'W A S D เดิน · ลากเมาส์มองรอบ · F ว่ายน้ำ · Shift เร็วขึ้น · E โต้ตอบ',
      pc: [['W A S D', 'เดินในอุโมงค์แก้ว (กด Shift เพื่อวิ่ง)'], ['ลากเมาส์', 'มองรอบตัว'], ['F', 'ว่ายน้ำ หรือกลับมาเดิน'], ['Space / C', 'ลอยขึ้น / ดำลง ขณะว่ายน้ำ'], ['E', 'ทักทาย ขึ้นเรือดำน้ำ'], ['L', 'เป่าฟองอากาศ'], ['ปุ่มด้านบน', 'ไปสถานที่หรือขึ้นยานพาหนะ'], ['ล้อเมาส์', 'ซูม']],
      touch: [['วงกลมซ้าย', 'ดันเพื่อเดินหรือว่ายไปทางที่มอง'], ['ลากบนจอ', 'มองรอบตัว'], ['แตะคน', 'ทักทาย'], ['ปุ่มด้านบน', 'ไปสถานที่หรือขึ้นเรือดำน้ำ'], ['ปุ่มขวา', 'เป่าฟอง ว่ายน้ำ ลงจากเรือ'], ['ถ่างสองนิ้ว', 'ซูม']],
      spots: [['อุโมงค์แก้ว', 'อุโมงค์แก้วกลางเมือง', 'ทางเดินแก้วทอดไปตามคลองเหนือถนนเดิม ข้างในมีอากาศหายใจ จึงเดินชมเมืองได้โดยไม่ต้องใส่ชุดดำน้ำ'],
        ['ประตูเมือง', 'ประตูเมืองใต้น้ำ', 'กำแพงอิฐและประตูไม้ที่ได้แรงบันดาลใจจากประตูท่าแพ วันนี้มีปะการังและสาหร่ายขึ้นปกคลุม'],
        ['สะพานเก่า', 'สะพานเก่าและคลอง', 'สะพานปูนลูกกรงโค้งข้ามคลองลึก ฝูงปลาชอบว่ายลอดใต้สะพาน ลองว่ายลงไปดูใกล้ ๆ ได้'],
        ['สวนปะการัง', 'โดมสวนปะการัง', 'โดมแก้วเลี้ยงปะการังและต้นไม้ไว้ข้างใน เพื่อนำไปปลูกคืนรอบเมืองเก่า'],
        ['เจดีย์ทอง', 'เจดีย์ทองใต้น้ำ', 'เจดีย์หุ้มทองและวิหารล้านนายังส่องแสงอยู่กลางเมืองเก่า มีเต่าและกระเบนว่ายวนอยู่ด้านบน'],
        ['มุมสูง', 'เหนือหลังคาเมือง', 'มองเห็นทั้งวัด คลอง อุโมงค์แก้ว และหอคอยคู่ในครั้งเดียว'],
        ['ดอยสุเทพ', 'วัดบนดอยใต้น้ำ', 'เจดีย์ทองบนยอดดอย ได้แรงบันดาลใจจากพระธาตุดอยสุเทพ วันนี้มีสาหร่ายสูงขึ้นแทรกแนวต้นไม้'],
        ['วิวจากดอย', 'มองเมืองจากบนดอย', 'ลอยตัวเหนือบันไดนาค มองเห็นแสงไฟของเมืองใต้น้ำเบื้องล่าง'],
        ['ซากเรือ', 'ซากเรือเดินแม่น้ำ', 'เรือเหล็กเก่าจมเอียงอยู่บนพื้นทราย ตัวเรือผุเป็นช่องให้ปลาว่ายผ่าน มีปะการังและสาหร่ายขึ้นรอบลำ']],
      hello: ['ยินดีต้อนรับสู่เมืองใต้น้ำ', 'ลองนั่งเรือดำน้ำดูสิ', 'เมื่อกี้เห็นกระเบนตัวใหญ่ว่ายผ่านไป', 'ว่ายออกไปดูเจดีย์หรือยัง', 'ตอนกลางคืนไฟในเมืองสวยมาก'],
    },
    him: 'สวัสดีครับ', her: 'สวัสดีค่ะ', hello: ['ยินดีต้อนรับสู่เมืองของเรา', 'ลองนั่งเรือรอบคูเมืองดูสิ', 'ข้าวซอยร้านนั้นอร่อยนะ', 'ขึ้นไปดูวิวบนดาดฟ้าหรือยัง', 'คืนนี้โคมสวยมาก'],
  },
  en: {
    sound: 'Sound', greet: 'Greet', shop: 'See what is for sale', pray: 'Pay respect to the Buddha', wallet: n => `Play money: ${n} baht`, bag: b => 'In your bag: ' + b, empty: 'nothing yet', poor: 'Not enough', baht: n => n + ' baht',
    thanks: ['Khop khun kha!', 'Come back soon!', 'You will love it'], bless: 'A wish for you', offered: 'You offered a garland. ',
    blessings: ['May you be healthy and travel safely.', 'May your family live in peace.', 'May your mind be calm and your work go well.'],
    stalls: [['Fruit and flowers', ['Longan', 40], ['Strawberries', 50], ['Mango', 35], ['Garland', 20]], ['Lanna cloth', ['Sinh skirt', 250], ['Indigo shirt', 180], ['Scarf', 120], ['Paper umbrella', 150]], ['Crafts', ['Embroidered bag', 160], ['Carved elephant', 140], ['Silver bangle', 220], ['Garland', 20]], ['Food cart', ['Khao soi', 50], ['Sai ua sausage', 40], ['Mango sticky rice', 60], ['Thai tea', 30]], ['Noodle boat', ['Boat noodles', 45], ['Coconut pancakes', 25], ['Grilled pork', 30], ['Old-style coffee', 25]], ['Fruit boat', ['Young coconut', 35], ['Pomelo', 45], ['Bananas', 20], ['Greens', 25]], ['Flower and basket boat', ['Lotus', 20], ['Garland', 20], ['Palm-leaf hat', 90], ['Rattan basket', 130]]],
    sell: 'Sell ', earn: n => `Get ${n} baht`, trade: ' · Goods from the street market sell well here', round: 'Walk in meditation around the hall', climb: 'Climb the serpent stair', ownWay: ' · walk to stop',
    paces: ['Right foot, softly', 'Left foot, softly'], lap: p => `Around the hall ${p}%`, rounded: ['One full round', 'You walked once around with the hall on your right. Walk another round, or go in and pay respect to the Buddha.'],
    stair: (n, all) => `Step ${n} of ${all}`, summit: ['You reached the chedi', 'You climbed every step of the serpent stair. The golden chedi is before you, and the whole city lies behind you.'],
    tour: [[-90, 'The moat on the left runs around all four sides of the old town. You can take a boat on it.'], [-22, 'Over the wall you can see the golden chedi and halls with tiered roofs.'], [18, 'Further in stands the ancient brick chedi with its broken top.'], [56, 'The walking street. Hop off to try khao soi and sai ua.'], [92, 'The city gate. The plaza in front hosts markets and festivals.'], [190, 'The garden towers of the new city. We will turn around soon and see the other side.']],
    menu: 'Menu', autohide: 'Hide menus automatically', people: 'People', lanterns: 'Sky lanterns', cars: 'Cars', hand: 'Hand gestures', goHand: 'Enter with hand control', handWhere: 'Hand control needs the camera, which works when this site is opened directly over https. This page blocks it.',
    mist: 'Fog', mists: ['Off', 'Light', 'Normal', 'Thick'], detail: 'Model detail', details: ['Low', 'Medium', 'High'], picture: 'Picture quality', pictures: ['Automatic', 'Low', 'Medium', 'High', 'Highest'], private: 'Uses the front camera. Pictures stay on this device.',
    handLoad: 'Starting camera…', handOff: 'Cannot open the camera. Check the browser permission', handNet: 'Cannot load the gesture reader. Check the internet', handNone: 'Show your hand to the camera',
    signs: { Pointing_Up: ['Point up', 'Walk, move sideways to turn'], Thumb_Down: ['Thumb down', 'Walk back'], Open_Palm: ['Open hand', 'Move the pointer, to the edge to turn'], Closed_Fist: ['Fist', 'Select what the pointer is on'], Zoom_In: ['Thumb and finger apart', 'Zoom in'], Zoom_Out: ['Thumb and finger pinched', 'Zoom out'], Thumb_Up: ['Thumb up', 'Interact, board, get off'], Victory: ['Two fingers', 'Release a lantern'], ILoveYou: ['Love sign', 'Fly'] },
    pickTheme: 'Choose a world to enter', city: 'Futuristic Chiang Mai', citySub: 'Golden temples, a market, sky lanterns and garden towers', under: 'Underwater World Chiang Mai', underSub: 'A glass tunnel, coral reefs and submarines', langBack: 'Change language',
    title: 'Futuristic Chiang Mai', view: '3D city, drag to look around', places: 'Go to a place', help: 'How to use, theme, language', full: 'Full screen', close: 'Close', loading: 'Loading the city',
    lantern: 'Release lantern', fly: 'Fly', time: 'Time', day: 'Day', dusk: 'Dusk', night: 'Night', auto: 'Let time run',
    keys: 'W A S D walk · drag to look · Shift run · E interact', how: 'How to use', back: 'Change theme or language', go: 'Enter the city', load: p => `Loading ${p}%`, build: 'Building the city…',
    fail: 'Could not load. Please reload the page', nogl: 'This browser cannot show 3D. Try updating it, or use a recent Chrome, Edge or Safari',
    ride: n => 'Ride the ' + n, leave: n => 'Leave the ' + n, read: n => 'Read about the ' + n[0].toLowerCase() + n.slice(1),
    pc: [['W A S D', 'Walk (hold Shift to run)'], ['Drag', 'Look around'], ['E', 'Shop, greet, pray, board'], ['Click', 'Greet a person'], ['L / F', 'Release a lantern / fly'], ['Top bar', 'Jump to a place or a ride'], ['Wheel', 'Zoom'], ['Menu', 'People, lanterns, cars, hand control']],
    touch: [['Left circle', 'Push to walk, push fully to run'], ['Drag', 'Look around'], ['Tap', 'Greet a person'], ['Top bar', 'Jump to a place or a ride'], ['Right side', 'Release a lantern, fly, get off'], ['Pinch', 'Zoom'], ['Menu', 'People, lanterns, cars']],
    spots: [['City gate', 'City gate and wall', 'A brick wall and wooden gate inspired by Tha Phae Gate. The plaza in front hosts markets and festivals.'],
      ['Walking street', 'Walking street', 'Food, woven cloth and crafts line the road. Cars stop if you stand in their way. Try greeting the people passing by.'],
      ['Temple', 'Golden chedi and Lanna halls', 'A gilded chedi among halls with tiered Lanna roofs. Nagas guard the stairs and finials crown each gable.'],
      ['Brick chedi', 'Ancient brick chedi', 'Inspired by Chedi Luang, which lost its spire in an earthquake long ago and still stands broken today.'],
      ['Rooftop', 'Sky terrace', 'A roof garden looking over the whole old town, the garden towers and the temple on the hill.'],
      ['Prayer hall', 'Prayer hall and Buddha', 'Take off your shoes before the stairs, then walk to the far end to pay respect to the Buddha.'],
      ['Doi Suthep', 'The temple on the hill', 'A golden chedi on a wide stone court, inspired by Wat Phra That Doi Suthep. A long serpent stair runs from the court down to the city.'],
      ['Hill view', 'The city from the hill', 'From above the serpent stair in front of the temple court, look over the old town, the garden towers and the districts around them.'],
      ['Rice fields', 'Rice fields and a village temple', 'Green and ripe rice south of the city, with field huts, haystacks, water buffalo and a small village temple.'],
      ['River', 'The river and its bridge', 'The river east of the city, inspired by the Ping, with a road bridge and boats along its banks.'],
      ['Floating market', 'Floating market on the moat', 'You are on the boat. Close this card and it drifts past the sellers. When one is near, choose to see the goods: the boat waits while you buy, or sell what is in your bag.'],
      ['Walking meditation', 'Walking meditation around the hall', 'A stone path for slow walking, with the hall on your right hand. Join the monks and lay people.'],
      ['Climb Doi Suthep', 'The serpent stair of Doi Suthep', 'A long stair between two serpents. Climb it yourself or let the walk lead you, up to the golden chedi.']],
    boat: 'boat', tuk: 'tuk-tuk', red: 'red songthaew', tram: 'city tram', train: 'monorail', taxi: 'air taxi',
    sea: {
      title: 'Underwater World Chiang Mai', view: '3D underwater city, drag to look around', lantern: 'Blow bubbles', fly: 'Swim', go: 'Dive in', build: 'Building the underwater city…', goHand: 'Dive in with hand control', sub: 'submarine',
      keys: 'W A S D walk · drag to look · F swim · Shift faster · E interact',
      pc: [['W A S D', 'Walk in the glass tunnel (hold Shift to run)'], ['Drag', 'Look around'], ['F', 'Swim, or walk again'], ['Space / C', 'Rise / sink while swimming'], ['E', 'Greet, board a submarine'], ['L', 'Blow bubbles'], ['Top bar', 'Jump to a place or a ride'], ['Wheel', 'Zoom']],
      touch: [['Left circle', 'Push to walk, or swim where you look'], ['Drag', 'Look around'], ['Tap', 'Greet a person'], ['Top bar', 'Jump to a place or a submarine'], ['Right side', 'Blow bubbles, swim, get off'], ['Pinch', 'Zoom']],
      spots: [['Glass tunnel', 'The glass tunnel', 'A glass walkway follows the canal above the old street. It is filled with air, so you can see the city without diving gear.'],
        ['City gate', 'The sunken city gate', 'A brick wall and wooden gate inspired by Tha Phae Gate, now overgrown with coral and weed.'],
        ['Old bridge', 'The old bridge and canal', 'A curved bridge with stone railings over the deep canal. Fish like to pass underneath. Swim down for a closer look.'],
        ['Coral garden', 'The coral garden dome', 'Glass domes raise coral and trees that are planted back around the old town.'],
        ['Golden chedi', 'The underwater chedi', 'The gilded chedi and Lanna halls still glow in the old town, with turtles and rays circling above.'],
        ['High view', 'Above the roofs', 'See the temples, the canal, the glass tunnel and the twin towers all at once.'],
        ['Doi Suthep', 'The sunken hill temple', 'A golden chedi on the hilltop, inspired by Wat Phra That Doi Suthep. Tall weed now grows among the trees.'],
        ['Hill view', 'The city from the hill', 'Float above the serpent stair and look down on the lights of the underwater city.'],
        ['Shipwreck', 'The river steamer', 'An old iron boat lies tilted on the sand. Fish pass through the holes in its hull, and coral and kelp grow around it.']],
      hello: ['Welcome to the underwater city', 'You should try a submarine ride', 'A huge manta ray just swam past', 'Have you swum out to the chedi?', 'The city lights are lovely at night'],
    },
    him: 'Sawasdee khrap!', her: 'Sawasdee kha!', hello: ['Welcome to our city', 'Try a boat ride around the moat', 'The khao soi over there is great', 'Have you seen the view from the rooftop?', 'The lanterns are lovely tonight'],
  },
};
let SEA = false, theme = '';      // the theme is fixed once a city is being built; choosing the other one loads the page again
let lang = 'th', W = WORDS.th, touch = matchMedia('(pointer:coarse)').matches, loading = { p: 0 };
const steps = () => $('steps').replaceChildren(...W[touch ? 'touch' : 'pc'].map(([k, v]) => { const li = document.createElement('li'), b = document.createElement('b'), s = document.createElement('span'); b.textContent = k; s.textContent = v; li.append(b, s); return li; }));
function goLabel() { $('go').textContent = loading.fail ? W[loading.fail] : loading.done ? W.go : loading.p < 100 ? W.load(loading.p) : W.build; $('bar').value = loading.p; show($('bar'), !loading.done && !loading.fail); $('go').disabled = $('goHand').disabled = !loading.done; show($('goHand'), canHand() && !hand.on); }
function setTouch(on) { touch = on; document.documentElement.classList.toggle('touch', on); $('stick').hidden = !on; steps(); }
function setLang(l) {
  lang = l; W = SEA ? { ...WORDS[l], ...WORDS[l].sea } : WORDS[l];
  document.documentElement.lang = l; document.title = W.title;
  document.querySelectorAll('[data-i]').forEach(e => e.textContent = W[e.dataset.i]);
  document.querySelectorAll('[data-label]').forEach(e => e.setAttribute('aria-label', W[e.dataset.label]));
  const chip = (t, icon, f) => { const b = document.createElement('button'); b.innerHTML = `<svg aria-hidden="true"><use href="#i-${icon}"/></svg>`; b.append(t); b.onclick = f; return b; };
  $('places').replaceChildren(...spots.map((s, i) => chip(W.spots[i][0], 'pin', () => { goTo(s); card(s); })), ...rides.map(k => chip(W.ride(W[k]), 'ride', () => board(k))));
  if (player.ride) $('exit').lastElementChild.textContent = W.leave(W[player.ride.kind]);
  here = -1; mark();
  show($('card'), false); $('prompt').dataset.x = '';
  $('signs').querySelector('ul').replaceChildren(...Object.values(W.signs).map(([k, v]) => { const li = document.createElement('li'), b = document.createElement('b'); b.textContent = k; li.append(b, v); return li; }));
  for (const [id, list] of [['o-mist', W.mists], ['o-detail', W.details], ['o-picture', W.pictures]]) { const e = $(id), v = e.value; e.replaceChildren(...list.map((t, i) => new Option(t, i))); if (v) e.value = v; }
  steps(); goLabel();
}
let themeChosen; const themeReady = new Promise(f => themeChosen = f);
function setTheme(t) {
  if (theme && theme !== t) { location.hash = t + '-' + lang; location.reload(); return false; }
  if (!theme) {
    theme = t; SEA = t === 'sea'; document.documentElement.classList.toggle('sea', SEA);
    if (SEA) { spots.splice(0, spots.length, ...SEASPOTS); rides.splice(0, rides.length, 'sub', 'train'); for (const k of ['lanterns', 'cars']) $('o-' + k).closest('label').hidden = true; }
    themeChosen();
  }
  setLang(lang); return true;
}
/** Pages: language, theme, how to use. Then the city. */
function bindStart() {
  const turn = p => {      // the browser's Back and Forward walk through the same pages
    if (p === 'city') return loading.done ? enter() : turn('how');
    if (p === 'how' && !theme) p = 'theme';
    show($('start'), true); for (const k of ['pick', 'theme', 'how']) show($(k), p === k);
    keys.clear(); (p === 'how' && loading.done ? $('go') : $(p).querySelector('h1,h2')).focus({ preventScroll: true });
  };
  const enter = () => { show($('start'), false); show($('hud'), true); $('view').focus(); wake(); startSound(); };
  const page = p => { history.pushState({ page: p }, ''); turn(p); };
  addEventListener('popstate', e => turn(e.state?.page || 'pick'));
  document.querySelectorAll('[data-lang]').forEach(b => b.onclick = () => { setLang(b.dataset.lang); page('theme'); });
  document.querySelectorAll('[data-theme]').forEach(b => b.onclick = () => setTheme(b.dataset.theme) && page('how'));
  $('back').onclick = () => page('theme'); $('langBack').onclick = () => page('pick');
  $('help').onclick = () => { openMenu(false); goLabel(); page('how'); };
  $('go').onclick = () => page('city');
  $('goHand').onclick = () => { $('go').onclick(); startHand(true); };
  const can = document.fullscreenEnabled || document.webkitFullscreenEnabled;
  show($('full'), !!can); document.documentElement.classList.toggle('canfull', !!can);
  addEventListener('pointerdown', e => { if ((e.pointerType === 'touch') !== touch && e.pointerType !== 'pen') setTouch(e.pointerType === 'touch'); }, true);      // tablets with a mouse, laptops with a touch screen
  setTouch(touch); setLang('th');
  const [, t, l] = location.hash.match(/^#(city|sea)-(th|en)$/) || [];      // coming back from a change of theme, or a shared link
  if (t) { history.replaceState(null, '', location.pathname + location.search); setLang(l); setTheme(t); page('how'); }
}

// ---------- renderer ----------
let renderer;
try { renderer = new THREE.WebGLRenderer({ canvas: $('view'), powerPreference: 'high-performance' }); }
catch (e) { document.querySelectorAll('[data-lang]').forEach(b => b.onclick = () => alertPage(b.dataset.lang)); throw e; }
function alertPage(l) { $('pick').querySelector('p').textContent = WORDS[l].nogl; }
renderer.toneMapping = THREE.AgXToneMapping;      // like film: strong colours fade towards white instead of glowing
{
  const c = THREE.ShaderChunk, a = 'color = agxDefaultContrastApprox( color );'; if (!c.tonemapping_pars_fragment.includes(a)) throw Error('three.js changed: ' + a);
  c.tonemapping_pars_fragment = c.tonemapping_pars_fragment.replace(a, a + 'color=pow(max(color,0.),vec3(1.28));color=mix(vec3(dot(color,vec3(.2126,.7152,.0722))),color,1.24);');
  // the air: far things turn paler and bluer. The underwater theme replaces this with water
  // mist lies in the low ground in drifting banks, thins out upwards, and lights up towards the sun
  c.fog_pars_vertex = c.fog_pars_vertex.replace('varying float vFogDepth;', 'varying float vFogDepth;varying vec3 vFogRay;');
  c.fog_vertex = c.fog_vertex.replace('vFogDepth = - mvPosition.z;', 'vFogDepth = - mvPosition.z;vFogRay=(vec4(mvPosition.xyz,0.)*viewMatrix).xyz;');
  c.fog_pars_fragment = c.fog_pars_fragment.replace('varying float vFogDepth;', `varying float vFogDepth;varying vec3 vFogRay;uniform vec4 uMist,uMistC,uMistS;
    float mistWave(vec2 p){p+=sin(p.yx*.43+uMist.y*.05)*1.7;return .5+.25*(sin(p.x+uMist.y*.11)*cos(p.y*.83-uMist.y*.07)+sin(p.x*.47-p.y*.61+uMist.y*.06));}
    vec4 mist(vec3 ray){float l=length(ray),s=ray.y/uMist.z,low=max(cameraPosition.y,0.)/uMist.z;s=abs(s)<1e-3?1e-3:s;
      float far=max(l-12.,0.),od=uMist.x*far*exp(-low)*(1.-exp(-clamp(s,-low-.5,40.)))/s;      // the density falls with height, summed along the line of sight
      vec2 e=(cameraPosition.xz+ray.xz)*.021,m=(cameraPosition.xz+ray.xz*.5)*.021;
      od*=mix(1.,.35+.8*mistWave(e)+.5*mistWave(m),exp(-max(l-900.,0.)*.002)*smoothstep(0.,60.,l));
      float g=pow(max(dot(ray/max(l,1e-3),uMistS.xyz),0.),6.);
      return vec4(uMistC.rgb*(1.+g*vec3(1.,.72,.45)*uMistS.w),1.-exp(-min(od,uMistC.w)));}`);
  if (!c.fog_vertex.includes('vFogRay') || !c.fog_pars_vertex.includes('vFogRay') || !c.fog_pars_fragment.includes('vFogRay')) throw Error('three.js changed: fog');
  c.fog_fragment = `#ifdef USE_FOG
    vec3 airT=exp(-max(vFogDepth-40.,0.)*uMist.w*vec3(.00030,.00042,.00062));gl_FragColor.rgb=gl_FragColor.rgb*airT+fogColor*(1.-airT);
    vec4 mst=mist(vFogRay);gl_FragColor.rgb=mix(gl_FragColor.rgb,mst.rgb,mst.a);
  #endif`;
}
// density, time, height over which it thins out, clearness of the air or the water; colour and how thick it can get; where the sun is and how much it lights the mist.
// Plain objects: three.js copies vectors into every material, these it keeps, so one change reaches all
const MIST = { uMist: { value: { x: 0, y: 0, z: 15, w: 1 } }, uMistC: { value: { x: 1, y: 1, z: 1, w: 2.3 } }, uMistS: { value: { x: 0, y: 1, z: 0, w: 0 } } };
const MISTS = [[0, .45], [.4, .7], [1, 1], [1.9, 1.5]];      // the visitor's choice: share of the mist, and of the haze
let mistLevel = 2;
for (const l of Object.values(THREE.ShaderLib)) if (l.uniforms.fogColor) Object.assign(l.uniforms, MIST);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.shadowMap.autoUpdate = false;
const scene = new THREE.Scene();
scene.fog = new THREE.FogExp2(0x000000, .0007);
const camera = new THREE.PerspectiveCamera(68, 1, .12, 5000);
camera.rotation.order = 'YXZ';
camera.layers.enable(1);      // layer 1: the distant crowd, left out of puddle reflections
const target = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4, depthTexture: new THREE.DepthTexture(4, 4, THREE.UnsignedIntType) });
const composer = new EffectComposer(renderer, target);
const bloom = new UnrealBloomPass(new THREE.Vector2(4, 4), .3, .5, 1);
composer.addPass(new RenderPass(scene, camera));
const ao = new AOPass(camera);
composer.addPass(ao);
composer.addPass(bloom);
composer.addPass(new OutputPass());
// one sun, two shadow pictures: a fine one around the visitor, drawn often so people, leaves and cars move in it, and a coarse one for the rest
const sunLight = (r, bias, normalBias) => { const l = new THREE.DirectionalLight(0xffffff, 3); l.castShadow = true; l.shadow.mapSize.set(2048, 2048); l.shadow.autoUpdate = false; l.shadow.bias = bias; l.shadow.normalBias = normalBias; l.shadow.radius = .5 / r; Object.assign(l.shadow.camera, { left: -r, right: r, top: r, bottom: -r, near: 1, far: 700 }); scene.add(l, l.target); return l; };
const NEAR = 34, sunNear = sunLight(NEAR, -.0002, .02), sun = sunLight(120, -.0004, .07);
{
  const c = THREE.ShaderChunk, swap = (a, b, k = 'lights_fragment_begin') => { if (!c[k].includes(a)) throw Error('three.js changed: ' + a); c[k] = c[k].replace(a, b); };
  swap('DirectionalLightShadow directionalLightShadow;', 'DirectionalLightShadow directionalLightShadow;vec2 nearUv=abs(vDirectionalShadowCoord[0].xy/vDirectionalShadowCoord[0].w-.5);float nearSun=1.-smoothstep(.43,.49,max(nearUv.x,nearUv.y));');
  swap('directionalLightShadow = directionalLightShadows[ i ];', 'directionalLightShadow = directionalLightShadows[ i ];gShare=UNROLLED_LOOP_INDEX==0?nearSun:1.-nearSun;directLight.color*=gShare;');
  // a shadow is sharp where it starts and softer the further its caster is, as under a real sun; shadowRadius carries picture widths per metre
  swap('float getShadow(', `uniform float uSoft;float gShare=1.;
    vec2 disc(int i,float n,float a){a+=float(i)*2.39996;return vec2(cos(a),sin(a))*sqrt((float(i)+.5)/n);}
    float softShadow(sampler2D m,vec3 c,vec2 slope,float wide,float texel){
      float a=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))))*6.2832,z=0.,n=0.,s=0.;
      for(int i=0;i<16;i++){vec2 o=disc(i,16.,a)*.26*wide;float d=unpackRGBAToDepth(textureLod(m,c.xy+o,0.));if(d<c.z+dot(o,slope)){z+=d;n++;}}
      if(n<.5)return 1.;
      float w=max(min((c.z-z/n)*699.*.017,.55)*wide,texel*1.4);
      for(int i=0;i<16;i++){vec2 o=disc(i,16.,a)*w;s+=step(c.z+dot(o,slope),unpackRGBAToDepth(textureLod(m,c.xy+o,0.)));}
      return mix(1.,s/16.,min(n/3.,1.));}
    float getShadow(`, 'shadowmap_pars_fragment');
  swap('bool inFrustum = shadowCoord.x', `vec3 sx=dFdx(shadowCoord.xyz),sy=dFdy(shadowCoord.xyz);float det=sx.x*sy.y-sx.y*sy.x,most=4./(699.*max(shadowRadius,1e-5));
    vec2 slope=abs(det)<1e-14?vec2(0.):clamp(vec2(sy.y*sx.z-sx.y*sy.z,sx.x*sy.z-sy.x*sx.z)/det,-most,most);
    if(gShare<=0.)return 1.;
    bool inFrustum = shadowCoord.x`, 'shadowmap_pars_fragment');
  swap('if ( frustumTest ) {', 'if(frustumTest&&uSoft>.5)shadow=softShadow(shadowMap,shadowCoord.xyz,slope,shadowRadius,1./shadowMapSize.x);else if ( frustumTest ) {', 'shadowmap_pars_fragment');
}
const L1 = V(), L2 = V(), L3 = V();
/** Centre a shadow picture on p, in whole texels so its edges do not crawl. */
function aim(l, p) {
  const d = sun.userData.dir, r = l.shadow.camera.right, px = 2 * r / l.shadow.mapSize.x;
  L1.set(0, 1, 0).cross(d).normalize(); L2.crossVectors(d, L1);
  const u = p.dot(L1), v = p.dot(L2);
  l.target.position.copy(p).addScaledVector(L1, Math.round(u / px) * px - u).addScaledVector(L2, Math.round(v / px) * px - v);
  l.position.copy(l.target.position).addScaledVector(d, 320);
  l.shadow.needsUpdate = true;
}
const hemi = new THREE.HemisphereLight(0xffffff, 0x445533, 1);
scene.add(hemi);

// ---------- shared shader uniforms ----------
const GLOW = { x: -160, z: -510, w: 460, h: 580 };       // ground area covered by the lamp-light map, up to the temple hill
const mirror = { rt: new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType }), cam: new THREE.PerspectiveCamera(), on: true };
const U = {
  uSoft: { value: 1 },
  uTime: { value: 0 }, uNight: { value: 1 }, uGlow: { value: null }, uMirror: { value: mirror.rt.texture },
  uSun: { value: new THREE.Vector3(0, 1, 0) }, uSunC: { value: new THREE.Color(0) },
  uMirrorVP: { value: new THREE.Matrix4() }, uMirrorOn: { value: 1 }, uBoat: { value: Array.from({ length: 5 }, () => new THREE.Vector4(1e5, 1e5, 1, 0)) },
  uHall: { value: new THREE.Vector4(1e5, 1e5, 1, 0) }, uHallS: { value: new THREE.Vector4(1, 1, 0, 5) }, uGrow: { value: 26 }, px: { value: 900 },
};
const NOISE = `
float h3(vec3 p){p=fract(p*.3183099+.1);p*=17.;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}
float n3(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);
 return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),
  mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fb(vec3 p){return n3(p)*.55+n3(p*2.3+7.)*.29+n3(p*5.1+3.)*.16;}`;

/** Small tiling cloud picture: R coarse, G fine. */
function noiseMap(n = 256) {
  const a = new Uint8Array(n * n * 4), grid = f => { const g = Float32Array.from({ length: f * f }, Math.random); return (x, y) => {
    x *= f / n; y *= f / n; const i = Math.floor(x), j = Math.floor(y), u = smoothstep(x - i, 0, 1), v = smoothstep(y - j, 0, 1), q = (a, b) => g[(b % f) * f + a % f];
    return lerp(lerp(q(i, j), q(i + 1, j), u), lerp(q(i, j + 1), q(i + 1, j + 1), u), v); }; };
  const A = [4, 8, 16, 32, 64].map(grid), B = [16, 32, 64, 128].map(grid);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const k = (y * n + x) * 4, sum = L => { let s = 0, w = 0; L.forEach((f, i) => { s += f(x, y) / 1.8 ** i; w += 1 / 1.8 ** i; }); return clamp((s / w - .5) * 1.5 + .5, 0, 1) * 255; };
    a[k] = sum(A); a[k + 1] = sum(B); a[k + 3] = 255;
  }
  const t = new THREE.DataTexture(a, n, n);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.needsUpdate = true;
  return t;
}
U.uNoise = { value: noiseMap() };

/** People with a real skeleton: every corner follows four bones, whose places are read from a picture of the baked movements (one row per moment). */
const FOLK = (walk, idle, wai, sit, ride, bones) => `attribute vec2 aPhase;attribute vec3 aTop,aLow;attribute vec4 _bone,_weight,_dye;uniform highp sampler2D uMoves;varying vec3 vDye;varying float vSkin;mat4 gBone;
  void moment(float row,float k,inout vec4 a,inout vec4 b,inout vec4 c){if(k<=0.)return;int y=int(row);for(int i=0;i<4;i++){float w=_weight[i]*k;if(w<=0.)continue;int x=int(_bone[i]+.5)*3;
    a+=w*texelFetch(uMoves,ivec2(x,y),0);b+=w*texelFetch(uMoves,ivec2(x+1,y),0);c+=w*texelFetch(uMoves,ivec2(x+2,y),0);}}
  void round2(float at,float n,float first,float k,inout vec4 a,inout vec4 b,inout vec4 c){float f=fract(at)*n,i=floor(f);moment(first+mod(i,n),k*(1.-f+i),a,b,c);moment(first+mod(i+1.,n),k*(f-i),a,b,c);}
  void pose(){vec4 a=vec4(0.),b=a,c=a;if(aPhase.y>1.5)round2(uTime*.13+aPhase.x*.37,${sit}.,${walk + idle + wai}.+(aPhase.y-2.)*${sit}.,1.,a,b,c);else{float wai=clamp(-aPhase.y,0.,1.),am=wai>0.?smoothstep(0.,.3,wai):clamp(aPhase.y,0.,1.);
    round2(uTime*.11+aPhase.x*.37,${idle}.,${walk}.,1.-am,a,b,c);
    if(wai>0.){float f=wai*${wai - 1}.,i=min(floor(f),${wai - 2}.);moment(${walk + idle}.+i,am*(1.-f+i),a,b,c);moment(${walk + idle + 1}.+i,am*(f-i),a,b,c);}
    else round2(aPhase.x*.159155,${walk}.,0.,am,a,b,c);}
    gBone=transpose(mat4(a,b,c,vec4(0.,0.,0.,1.)));vDye=mix(vec3(1.),aTop,_dye.r)*mix(vec3(1.),aLow,_dye.g);vSkin=_dye.b;}\n`;
/** No lawn is one green: sun-dried stretches, lusher hollows, worn spots. The ground and the blades on it share this tint. */
const LAWN = `vec3 lawn(vec2 p){float a=texture2D(uNoise,p*.011+.2).r,b=texture2D(uNoise,p*.047).r,c=texture2D(uNoise,p*.23+.6).r;
  vec3 t=mix(vec3(.80,.90,.86),vec3(1.34,1.14,.80),smoothstep(.38,.70,a*.6+b*.4))*mix(.74,1.16,b*.5+c*.5);return mix(t,vec3(1.30,.92,.74),smoothstep(.60,.78,c*.6+b*.4)*.55);}`;
/** A mountain is many woods: dry teak low down, evergreen in the hollows and near the top, pale new growth, and red earth where it is too steep to hold on. */
const FOREST = `{vec2 p=vW.xz;float a=texture2D(uNoise,p*.0016+.3).r,b=texture2D(uNoise,p*.0067).r,c=texture2D(uNoise,p*.031+.6).r,k=a*.55+b*.45;
  vec3 t=mix(vec3(1.42,1.16,.66),vec3(.62,.84,.70),smoothstep(.36,.62,k+vW.y*.0007-.04));t=mix(t,vec3(1.25,1.45,.72),smoothstep(.58,.72,c*.6+b*.4)*.5);diffuseColor.rgb*=t*(.72+.56*c);
  float up=normalize(inverseTransformDirection(normalize(vNormal),viewMatrix)).y;diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.15,.115,.075)*(.6+.8*c),smoothstep(.62,.46,up)*smoothstep(.46,.62,c*.5+b*.5)*.55);
  float q=distance(vW,cameraPosition),f=texture2D(uNoise,p*.19).r,g=texture2D(uNoise,p*.9+.4).g;diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.075,.085,.034)*(.45+1.1*f)*(.55+.9*g)*mix(vec3(1.),vec3(1.5,1.1,.75),smoothstep(.5,.7,c)),smoothstep(260.,60.,q)*.85);}`;
/** Adds lamp light, world-space grime, wet reflections and vertex motion to a glTF material. */
function patch(m, o = {}) {
  const wet = o.wet || 0, grime = o.grime || 0;
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, U);
    if (o.folk) s.uniforms.uMoves = m.uMoves;
    s.vertexShader = `varying vec3 vW;uniform float uTime,uGrow;${o.foliage ? 'varying float vAo;' : ''}${o.fabric ? 'varying vec3 vL;' : ''}
      mat2 rot(float a){float c=cos(a),s=sin(a);return mat2(c,s,-s,c);}\n${o.folk ? FOLK(...o.folk) : ''}` + s.vertexShader
      .replace('#include <uv_vertex>', '#include <uv_vertex>' + (o.folk ? '\npose();' : ''))
      .replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>' + (o.folk ? '\nobjectNormal=mat3(gBone)*objectNormal;' : ''))
      .replace('#include <begin_vertex>', '#include <begin_vertex>' + (o.folk ? '\ntransformed=(gBone*vec4(transformed,1.)).xyz;' : ''))
      .replace('#include <uv_vertex>', '#include <uv_vertex>' + (o.falls ? '\nvMapUv.y-=mod(uTime*.34,1.);' : ''))
      .replace('#include <project_vertex>', `
        ${o.foliage ? 'vAo=vColor.g;' : ''}${o.fabric ? 'vL=position;' : ''}
        vec4 wp=vec4(transformed,1.);
        #ifdef USE_INSTANCING
        wp=instanceMatrix*wp;
        #endif
        wp=modelMatrix*wp;vW=wp.xyz;
        ${o.blade ? `vec3 root=(modelMatrix*instanceMatrix*vec4(0.,0.,0.,1.)).xyz;float dq=distance(root.xz,cameraPosition.xz),up2=position.y*position.y*9.;
        transformed*=1.-smoothstep(uGrow*.6,uGrow*.95,dq);
        vec2 sway=vec2(sin(uTime*1.7+root.x*.45+root.z*.3),sin(uTime*1.3+root.z*.5))*.055+sin(uTime*4.+root.x*3.+root.z*5.)*.012;
        vec2 tread=root.xz-cameraPosition.xz;sway+=normalize(tread+.001)*.22*smoothstep(.75,.2,dq);
        vec3 push=vec3(sway.x,-.3*length(sway),sway.y)*up2;transformed+=(transpose(mat3(instanceMatrix))*push)*(1.-smoothstep(uGrow*.6,uGrow*.95,dq));` : ''}
        ${o.sway ? 'transformed.xz+=vec2(sin(uTime*.9+vW.x*.5+position.y*.7),cos(uTime*.7+vW.z*.5+position.y*.6))*position.y*.055;' : ''}
        ${o.swim ? `transformed.z+=sin(uTime*8.+position.x*7.+float(gl_InstanceID)*1.7)*${(.05 * o.swim).toFixed(3)}*smoothstep(.35,-.4,position.x);` : ''}
        ${o.cruise ? `transformed.z+=sin(uTime*1.3+position.x*4.+float(gl_InstanceID)*2.)*.055*smoothstep(.25,-.6,position.x);` : ''}
        ${o.pulse ? `{float pu=sin(uTime*2.1+float(gl_InstanceID)*2.3);transformed.xz*=1.+.13*pu*smoothstep(-.25,.2,position.y);transformed.y+=pu*.05;transformed.x+=sin(uTime*1.1+position.y*3.+float(gl_InstanceID))*.09*max(0.,-position.y);}` : ''}
        ${o.flap ? `transformed.y+=sin(uTime*1.7+float(gl_InstanceID)*1.9-abs(position.z)*.9)*pow(abs(position.z),1.4)*${o.flap.toFixed(3)};` : ''}
        ${o.wind ? `float gust=.6+.4*sin(uTime*.5+vW.x*.03);
        transformed+=${o.wind.toFixed(3)}*gust*vec3(sin(uTime*2.1+vW.x*.9+vW.y),.4*sin(uTime*3.3+vW.z*1.3),cos(uTime*1.7+vW.z*.8+vW.y*.7));` : ''}
        ${o.flag ? 'transformed.z+=sin(uTime*3.4+vW.y*1.3+vW.x*2.)*.22;transformed.x+=sin(uTime*2.3+vW.y*.8)*.12;' : ''}
        #include <project_vertex>`);
    s.fragmentShader = `${o.folk ? 'varying vec3 vDye;varying float vSkin;' : ''}${o.foliage ? 'varying float vAo;' : ''}${o.fabric ? 'varying vec3 vL;' : ''}uniform vec3 uSun,uSunC;varying vec3 vW;uniform float uTime,uNight,uMirrorOn;uniform sampler2D uGlow,uMirror,uNoise;uniform mat4 uMirrorVP;uniform vec4 uHall,uHallS,uBoat[5];float gWet=0.;
      vec2 hallAt(){vec2 d=vW.xz-uHall.xy;return vec2(dot(d,vec2(uHall.z,-uHall.w)),dot(d,vec2(-uHall.w,-uHall.z)));}
      float inHall(){vec2 q=abs(hallAt());return step(q.x,uHallS.x-.2)*step(q.y,uHallS.y-.2)*step(uHallS.z-.15,vW.y)*step(vW.y,uHallS.w);}
      vec3 mirrorAt(vec2 off){vec4 q=uMirrorVP*vec4(vW,1.);return texture2D(uMirror,clamp(q.xy/q.w*.5+.5+off,.002,.998)).rgb;}
      float h2(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
      ${o.lawn ? LAWN : ''}\n` + s.fragmentShader
      .replace('#include <map_fragment>', `#include <map_fragment>
        ${o.folk ? 'diffuseColor.rgb*=vDye;' : ''}
        ${grime ? `{float up=abs(normalize(cross(dFdx(vW),dFdy(vW))+vec3(0.,1e-9,0.)).y),al=vW.x+vW.z*.83;vec2 gp=up>.6?vW.xz:vec2(al,vW.y);
          float big=texture2D(uNoise,gp*.013).r,mid=texture2D(uNoise,gp*.071+.37).r,run=texture2D(uNoise,vec2(al*.16,vW.y*.011)).g;
          float dirt=smoothstep(.42,.72,big)*.55+smoothstep(.5,.8,mid)*.35+(1.-up)*smoothstep(.5,.72,run)*.65;
          dirt+=(1.-up)*smoothstep(1.5,.0,vW.y+mid)*.55*step(-.5,vW.y);
          diffuseColor.rgb*=mix(vec3(1.12),vec3(.34,.30,.25),clamp(dirt*${grime.toFixed(2)},0.,.85));
          float near=smoothstep(26.,3.,distance(vW,cameraPosition));if(near>0.)diffuseColor.rgb*=1.+near*((texture2D(uNoise,gp*.83).g-.5)*.42+(texture2D(uNoise,gp*3.1).g-.5)*.34);}` : ''}
        ${o.fabric ? 'vec2 cl=vec2(vL.x+vL.z*.83,vL.y+vL.z*.31);float wear=texture2D(uNoise,cl*.43).r,crease=texture2D(uNoise,cl*vec2(1.9,.7)).g,weave=texture2D(uNoise,cl*13.).g,seen=smoothstep(14.,2.,distance(vW,cameraPosition));diffuseColor.rgb*=.80+.34*wear+.16*(crease-.5)+.30*seen*(weave-.5);' : ''}
        ${o.lawn ? 'diffuseColor.rgb*=lawn(vW.xz);' : ''}
        ${o.falls ? '{vec4 f=texture2D(map,vec2(vMapUv.x*1.9+.37,vMapUv.y*.5+.21));diffuseColor.rgb=max(diffuseColor.rgb,f.rgb);diffuseColor.a=min(diffuseColor.a*.85+f.a*.75+.12,.97);}' : ''}
        ${o.forest ? FOREST : ''}
        ${SEA && grime && !o.leaf ? ALGAE : ''}
        ${o.polyps ? POLYPS : ''}
        ${wet ? `{float p=texture2D(uNoise,vW.xz*.021+.13).r;gWet=smoothstep(.55,.66,p-.045*(1.-uNight))*${wet.toFixed(2)};diffuseColor.rgb*=1.-.5*gWet;}` : ''}`)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
        ${o.folk ? 'roughnessFactor=abs(vSkin-.5)<.1?.1:mix(roughnessFactor,.5,vSkin);' : ''}
        ${o.leaf ? 'roughnessFactor*=.92+.16*h2(floor(vec2(vW.x+vW.z*.83,vW.y)*2.6)+1.7);' : ''}
        ${wet ? 'roughnessFactor=mix(roughnessFactor,.05,gWet);' : ''}`)
      .replace('#include <alphatest_fragment>', (o.foliage ? `{vec2 dx=dFdx(vMapUv)*512.,dy=dFdy(vMapUv)*512.;diffuseColor.a*=1.+.28*max(0.,.5*log2(max(dot(dx,dx),dot(dy,dy))));}\n` : '') + '#include <alphatest_fragment>')      // keeps far leaves from thinning out
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
        ${o.foliage ? 'normal=normalize(vNormal+1e-6);' : ''}
        ${o.forest ? 'normal=normalize(mix(normal,normalize(vNormal),smoothstep(420.,120.,distance(vW,cameraPosition))*.85));' : ''}
        ${o.fabric ? 'normal=normalize(normal+vec3(texture2D(uNoise,cl*vec2(1.9,.7)).rg-.5,0.)*.12*smoothstep(1.4,1.8,vL.y)+vec3(texture2D(uNoise,cl*17.).gr-.5,0.)*.22*seen);' : ''}
        ${o.polyps ? `{vec2 q=(vW.xz+vW.y*vec2(.7,-.6))*2.3;vec2 f=texture2D(uNoise,q).rg-.5,w=texture2D(uNoise,q*3.7).gr-.5;normal=normalize(normal+(vec3(f,0.)*.9+vec3(w,0.)*.7)*exp(-distance(vW,cameraPosition)*.05));}` : ''}
        ${o.ripples ? `{vec2 q=vW.xz+(texture2D(uNoise,vW.xz*.06).rg-.5)*2.6;float s=cos(dot(q,vec2(5.2,8.4)))*.30*exp(-distance(vW,cameraPosition)*.045);normal=normalize(normal+(viewMatrix*vec4(s*.53,0.,s*.85,0.)).xyz);diffuseColor.rgb*=1.+s*.55;}` : ''}
        ${o.leaf ? `{vec2 gc=vec2(vW.x+vW.z*.83,vW.y)*2.6;vec2 id=floor(gc);vec3 j=vec3(h2(id),h2(id+7.3),h2(id+3.1))-.5;normal=normalize(normal+j*.035);}` : ''}
        ${wet ? 'normal=normalize(mix(normal,normalize(vNormal)*faceDirection,gWet*.95));' : ''}`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        ${SEA && !o.folk && !o.glass ? CAUSTICS : ''}
        ${o.folk ? SEA ? FILL : RIM : ''}
        ${o.lit ? '{vec3 un=inverseTransformDirection(normal,viewMatrix);totalEmissiveRadiance*=.34+.55*max(-un.y,0.)+.62*un.x*un.x*(1.-abs(un.y));}' : ''}      // floodlit from below, so ledges and faces differ
        ${o.fabric ? 'totalEmissiveRadiance+=diffuseColor.rgb*uSunC*.10*max(0.,-dot(inverseTransformDirection(normal,viewMatrix),uSun))*smoothstep(1.7,1.9,vL.y);' : ''}
        ${o.foliage ? `{float back=pow(max(dot(normalize(vW-cameraPosition),uSun),0.),3.);totalEmissiveRadiance+=diffuseColor.rgb*vec3(1.05,1.2,.30)*uSunC*(.012+.11*back)*vAo;}` : ''}
        ${o.noGlow ? '' : `{vec2 g=(vW.xz-vec2(${GLOW.x}.,${GLOW.z}.))/vec2(${GLOW.w}.,${GLOW.h}.);
          if(g.x>0.&&g.x<1.&&g.y>0.&&g.y<1.){vec4 gh=texture2D(uGlow,g);vec3 gl=gh.rgb;      // light comes from where the map gets brighter, so faces turned away stay dark
            vec2 gd=vec2(texture2D(uGlow,g+vec2(1.5/${GLOW.w}.,0.)).r-gl.r,texture2D(uGlow,g+vec2(0.,1.5/${GLOW.h}.)).r-gl.r)*3./(gl.r+.02);
            gl*=.30+1.05*max(dot(inverseTransformDirection(normal,viewMatrix),normalize(vec3(gd.x,.55,gd.y))),0.);
            totalEmissiveRadiance+=diffuseColor.rgb*gl/(1.+.45*gl.r)*exp(-max(vW.y-gh.a-1.5,0.)*.2)*uNight;}}`}`)
      .replace('#include <aomap_fragment>', `#include <aomap_fragment>
        ${SEA && o.folk ? '{vec3 l=(reflectedLight.directDiffuse+reflectedLight.indirectDiffuse)/max(diffuseColor.rgb,.004);reflectedLight.directDiffuse=diffuseColor.rgb*mix(l,dot(l,vec3(.3,.5,.2))*vec3(1.12,1.,.86),.75);reflectedLight.indirectDiffuse=vec3(0.);}' : ''}
        if(inHall()>.5){vec2 hq=hallAt();float open=.20+.55*smoothstep(-uHallS.y+9.,-uHallS.y,hq.y);reflectedLight.indirectDiffuse*=open;reflectedLight.indirectSpecular*=max(open,.45)*vec3(1.,.85,.68);
          vec3 hn=inverseTransformDirection(normal,viewMatrix),lit=vec3(0.),shine=vec3(0.),hv=normalize(cameraPosition-vW);float gl=exp2(9.*(1.-roughnessFactor)+1.);
          for(int i=0;i<3;i++){vec3 lp=vec3(hq.x*.35-hq.x,uHallS.z+(i==0?2.2:4.6)-vW.y,(i==0?uHallS.y-6.5:float(i-1)*uHallS.y*.8-uHallS.y*.5)-hq.y);
            vec3 lw=vec3(uHall.z*lp.x-uHall.w*lp.z,lp.y,-uHall.w*lp.x-uHall.z*lp.z);float l2=dot(lw,lw);shine+=vec3(1.,.78,.52)*pow(max(dot(hn,normalize(lw/sqrt(l2)+hv)),0.),gl)*(gl*.05+.3)*(i==0?5.5:4.)/(3.+l2);lit+=vec3(1.,.70,.44)*(i==0?5.5:4.)*max(0.,dot(hn,lw/sqrt(l2))*.75+.25)/(3.+l2);}
          reflectedLight.indirectDiffuse+=diffuseColor.rgb*(lit+vec3(.10,.07,.045))*mix(3.2,1.9,uNight)*(1.-.75*metalnessFactor);
          reflectedLight.indirectSpecular+=mix(vec3(.04),diffuseColor.rgb,metalnessFactor)*shine*mix(5.,3.,uNight);}`)
      .replace('#include <opaque_fragment>', `
        ${wet || o.water ? `vec3 vd=normalize(cameraPosition-vW);float fr=pow(1.-clamp(vd.y,0.,1.),5.);` : ''}
        ${wet ? `outgoingLight=mix(outgoingLight,mirrorAt(vec2(0.)),uMirrorOn*(.05+.85*fr)*max(gWet,.12)*smoothstep(1.,.4,abs(vW.y)));` : ''}
        ${o.water ? `vec2 p=vW.xz,sl=vec2(0.);float ds=distance(vW,cameraPosition),foam=0.;
          vec2 wp=p+(texture2D(uNoise,p*.021+uTime*.004).rg-.5)*3.2;      // bends the wave fronts so they never line up
          for(int i=0;i<6;i++){float fi=float(i),a=fi*2.4+.6,k=.9*pow(1.62,fi);vec2 d=vec2(cos(a),sin(a));sl+=d*cos(dot(d,wp)*k-uTime*sqrt(9.8*k)*.62+fi*1.7)*.030*exp(-ds*k*.006);}
          sl+=(texture2D(uNoise,p*.31+uTime*vec2(.035,.021)).rg-texture2D(uNoise,p.yx*.27-uTime*vec2(.024,.031)).gr)*.13*exp(-ds*.02);
          for(int i=0;i<5;i++){vec2 q=p-uBoat[i].xy,d=uBoat[i].zw,sd=vec2(-d.y,d.x);float back=-dot(q,d)+2.6,sx=dot(q,sd),side=abs(sx);
            if(back>0.&&back<30.&&side<13.){float e=side-back*.34-.5,w=.35+back*.05,arm=exp(-e*e/(w*w))*exp(-back*.085);sl+=sd*sign(sx)*arm*sin(e*7.)*.30;
              float mid=exp(-side*side/(.5+back*.05))*exp(-back*.2);sl+=d*mid*sin(back*4.-uTime*5.)*.10;foam+=(arm*exp(-back*.18)*1.1+mid*.8)*smoothstep(.42,.72,texture2D(uNoise,p*.9-d*uTime*.12).g);}}
          vec3 wn=normalize(vec3(-sl.x,1.,-sl.y));float k=.04+.96*pow(1.-clamp(dot(vd,wn),0.,1.),5.);
          vec3 vr=normalize((viewMatrix*vec4(sl.x,0.,sl.y,0.)).xyz+1e-5)*length(sl);
          vec3 deep=outgoingLight*vec3(.42,.55,.45)+vec3(.003,.010,.009);
          outgoingLight=mix(deep*(1.+sl.x*1.6+sl.y*1.2),mirrorAt(clamp(vec2(vr.x,-abs(vr.z)-vr.y)*vec2(.22,.42)/(1.+ds*.012),-.12,.12)),clamp(k*1.15,0.,1.)*uMirrorOn);
          outgoingLight+=uSunC*(pow(max(dot(wn,normalize(vd+uSun)),0.),420.)*2.2)*step(.13,uSun.y);
          outgoingLight=mix(outgoingLight,(uSunC*.22+vec3(.05,.06,.08))*vec3(.95,1.,1.),clamp(foam,0.,.75));` : ''}
        #include <opaque_fragment>`);
    if (o.cell || o.mixed) {
      const [nx, ny] = o.cell || o.mixed, uv = m.map ? 'vMapUv' : 'vNormalMapUv', f = v => v.toFixed(1);
      const swap = (chunk, s, v) => THREE.ShaderChunk[chunk].replaceAll(`texture2D( ${s}, ${v} )`, `untile(${s})`);
      s.fragmentShader = `vec2 gUv,gA,gB,gDx,gDy;float gM;
        vec4 untile(sampler2D s){${o.cell ? 'return textureGrad(s,gUv+gA,gDx,gDy);' : 'return mix(textureGrad(s,gUv+gA,gDx,gDy),textureGrad(s,gUv+gB,gDx,gDy),gM);'}}\n` + s.fragmentShader
        .replace('#include <map_fragment>', `gUv=${uv};gDx=dFdx(gUv);gDy=dFdy(gUv);
          ${o.cell ? `vec2 id=floor(gUv*vec2(${f(nx)},${f(ny)}));gA=floor(vec2(h2(mod(id,97.)),h2(mod(id,89.)+5.3))*vec2(${f(nx)},${f(ny)}))/vec2(${f(nx)},${f(ny)});`
      : `float k=texture2D(uNoise,gUv*.19+.31).r*9.,i=floor(k);vec2 st=vec2(${f(nx)},${f(ny)});
          gA=floor(vec2(h2(vec2(i,1.7)),h2(vec2(i,6.1)))*st)/st;gB=floor(vec2(h2(vec2(i+1.,1.7)),h2(vec2(i+1.,6.1)))*st)/st;gM=smoothstep(.25,.75,k-i);`}
          ${swap('map_fragment', 'map', 'vMapUv')}`)
        .replace('#include <roughnessmap_fragment>', swap('roughnessmap_fragment', 'roughnessMap', 'vRoughnessMapUv'))
        .replace('#include <normal_fragment_maps>', swap('normal_fragment_maps', 'normalMap', 'vNormalMapUv'))
        .replace('#include <emissivemap_fragment>', swap('emissivemap_fragment', 'emissiveMap', 'vEmissiveMapUv'));
    }
  };
  m.customProgramCacheKey = () => JSON.stringify(o);
}

/** The lamps of the tunnel warm the visitors, and light that sinks into skin comes out red at the edges. */
/** On land: light glowing through the edges of ears, noses and fingers. */
const RIM = `{float rim=pow(max(1.-abs(dot(normal,normalize(vViewPosition))),0.),2.);totalEmissiveRadiance+=diffuseColor.rgb*vec3(.9,.26,.14)*rim*vSkin*(.03*uSunC+.05*uNight);}`;
const FILL = `{vec3 fn=inverseTransformDirection(normal,viewMatrix);float rim=pow(max(1.-abs(dot(normal,normalize(vViewPosition))),0.),2.);
  totalEmissiveRadiance+=diffuseColor.rgb*(vec3(1.,.80,.60)*(.16+.14*fn.y)+vec3(.9,.26,.14)*rim*vSkin*.12);}`;
const GRIME = { brick: .8, plaster: 1, wallwhite: .95, wall_cream: 1, wall_grey: 1, stone: .9, concrete: .9, roof_brown: .7, roof_red: .7, roof_grey: .7, red: .7, wood: .6, deck: .4,
  road: .7, paving: .6, line: .9, yellow: .9, white: .28, win_city: .8, win_city2: .8, win_city3: .8, win_city4: .8, rice: .35, ricegold: .35, win_shop: .7, grass: .4, soil: .4, forest: .5, gold: .22, goldplate: .3, goldlit: .15, bark: .4 };
/** How far a pattern may slide and still line up with itself. ROOMS: every window picks another room. MIXED: large patches fade between shifted copies. */
const ROOMS = { win_city: [8, 8], win_city2: [8, 8], win_city3: [8, 8], win_city4: [8, 8], win_tower: [8, 8], win_blue: [8, 8], win_shop: [8, 8], interior: [5, 4] };
const MIXED = { brick: [8, 12], paving: [8, 6], roof_brown: [20, 8], roof_red: [20, 8], roof_grey: [20, 8], wood: [12, 64], deck: [14, 64],
  ...Object.fromEntries('road grass soil forest rice ricegold plaster wallwhite wall_cream wall_grey stone concrete red line yellow gold goldlit bark'.split(' ').map(k => [k, [64, 64]])), goldplate: [6, 6] };
const night = [];                 // materials whose glow follows the clock: [material, base intensity, share kept by day]
function setup(m) {
  if (m.userData.done) return m;
  m.userData.done = true;
  const n = m.name.replace(/\.\d+$/, ''), o = {};
  if (/^leaf|^palm|flower|orchid|pinkbloom/.test(n)) o.wind = .07;
  if (/^tung|^f_e0b020/.test(n)) o.flag = 1;
  if (n === 'fall') { o.falls = 1; m.depthWrite = false; }
  if (n === 'forest') { o.forest = 1; m.envMapIntensity = .5; }
  if (n === 'water') o.water = 1;
  if (n === 'road' && !SEA) o.wet = .95;
  if (n === 'paving' && !SEA) o.wet = .7;
  if (n === 'kelp') o.sway = 1;
  if (SEA && /^gold(scale|plate)?$/.test(n)) { m.emissive.set(0xff9a2e); m.emissiveIntensity = .13; }      // the water takes the red out of gold
  if (/^coral/.test(n)) { o.polyps = 1; m.color.multiplyScalar(.72); m.roughness = .85; }
  if (n === 'sand') o.ripples = 1;
  if (SEA && n === 'white') m.color.multiplyScalar(.62);      // painted decks would burn out in the lights
  if (n === 'aqua') { o.glass = 1; m.depthWrite = false; m.envMapIntensity = 1.4; if (SEA) { m.roughness = .3; m.color.multiplyScalar(.3); } }      // a sharper glint on thin glass ribs flashes
  if (/^gold/.test(n)) { o.leaf = 1; m.roughness = Math.min(m.roughness, .8); }
  if (/^leaf/.test(n)) { o.foliage = 1; m.color.set(0x9aa38c); m.vertexColors = true; m.alphaToCoverage = true; m.roughness = .62; m.envMapIntensity = .45; }
  if (n === 'folkhair') m.envMapIntensity = .5;
  if (n === 'matte') o.fabric = 1;      // cloth and other dull things: worn, creased, and awnings (the only ones above 1.7 m) let some sun through
  if (GRIME[n]) o.grime = GRIME[n];
  if (n === 'grass') o.lawn = 1;
  if (n === 'goldlit') o.lit = 1;
  if (m.map || m.normalMap) { if (ROOMS[n]) o.cell = ROOMS[n]; else if (MIXED[n]) o.mixed = MIXED[n]; }
  if (/^lan_|bulb|warm|spark|headlight/.test(n)) o.noGlow = 1;
  if (/^win_|solar|canopy|^p_|gold|gable|laikham/.test(n)) m.envMapIntensity = 1.7;     // glass, paint and gold mirror the sky
  if (m.emissiveIntensity && (m.emissive.getHex() || m.emissiveMap)) night.push([m, m.emissiveIntensity, /teal|tail|sign|interior|shopfront/.test(n) ? .35 : /^lan_/.test(n) ? .5 : /head/.test(n) ? .2 : .04]);
  if (m.normalMap) m.normalMap.anisotropy = touch ? 2 : 8;
  if (m.map) m.map.anisotropy = touch ? 4 : 16;
  patch(m, o);
  if (o.wind) m.userData.depth = depthOf({ wind: o.wind });
  return m;
}
/** Shadow material that moves the same way as the model, so shadows walk and sway too. */
function depthOf(o) { const d = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking }); patch(d, { ...o, noGlow: 1 }); return d; }

// ---------- sky ----------
const sky = new THREE.Mesh(new THREE.SphereGeometry(4200, 48, 32), new THREE.ShaderMaterial({
  side: THREE.BackSide, depthWrite: false, fog: false,
  uniforms: { ...MIST, uTime: U.uTime, sunDir: { value: V(0, 1, 0) }, day: { value: 0 }, dusk: { value: 0 }, bake: { value: 0 } },
  vertexShader: 'varying vec3 d;void main(){d=normalize(position);gl_Position=(projectionMatrix*modelViewMatrix*vec4(position,1.)).xyww;}',
  fragmentShader: `varying vec3 d;uniform float uTime,day,dusk,bake;uniform vec3 sunDir;uniform vec4 uMist,uMistC,uMistS;${NOISE}
  void main(){vec3 v=normalize(d);float y=max(v.y,0.),sd=max(dot(v,sunDir),0.);
   vec3 nightC=mix(vec3(.060,.055,.105),vec3(.007,.012,.038),smoothstep(0.,.6,y));
   vec3 dayC=mix(vec3(.62,.74,.86),vec3(.13,.32,.72),pow(smoothstep(0.,.8,y),.6));
   vec3 duskC=mix(mix(vec3(.42,.24,.30),vec3(1.15,.46,.17),pow(sd,2.)),vec3(.07,.09,.26),smoothstep(0.,.5,y));
   vec3 c=mix(mix(nightC,duskC,dusk),dayC,day);
   vec2 q=v.xz/(y+.13);float cl=fb(vec3(q*1.1+uTime*.004,uTime*.006))*.7+fb(vec3(q*vec2(3.,2.2)-uTime*.006,4.))*.3;
   float cover=smoothstep(.47,.68,cl)*smoothstep(0.,.10,v.y);
   vec3 cc=mix(mix(vec3(.035,.035,.06),mix(vec3(.13,.09,.17),vec3(1.1,.42,.24),pow(sd,1.5)*(1.-.6*y)),dusk),mix(vec3(.62,.67,.74),vec3(1.25),smoothstep(.75,.5,cl)),day);
   c=mix(c,cc,cover*.85);
   vec3 sp=v*210.;float st=step(.9975,h3(floor(sp)))*smoothstep(.5,.1,length(fract(sp)-.5));
   c+=st*(1.-day)*(1.-dusk*.8)*(1.-cover)*smoothstep(.05,.3,v.y)*1.4;
   c+=vec3(1.,.72,.42)*(pow(sd,900.)*18.+pow(sd,24.)*.25)*max(day,dusk*.8)*(1.-cover*.7);
   float mn=dot(v,normalize(vec3(-sunDir.x,.55,-sunDir.z)));c+=vec3(.85,.9,1.)*smoothstep(.99984,.9999,mn)*2.2*(1.-day)*(1.-cover);
   float mk=1.-exp(-min(uMist.x*uMist.z*exp(-max(cameraPosition.y,0.)/uMist.z)/max(y,.004)*1.1,uMistC.w));mk=max(mk,min(uMist.x*55.,.8)*smoothstep(.075,0.,y));      // the same mist in front of the sky
   c=mix(c,uMistC.rgb*(1.+pow(max(dot(v,uMistS.xyz),0.),6.)*vec3(1.,.72,.45)*uMistS.w),mk*(1.-bake));
   c=mix(c,mix(vec3(.035,.022,.014),vec3(.11,.10,.07),day),bake*smoothstep(.02,-.10,v.y));
   gl_FragColor=vec4(c,1.);}`,
}));
const landSky = sky.material;
sky.frustumCulled = false;
sky.renderOrder = 1;
scene.add(sky);
const skyOnly = new THREE.Scene(), pmrem = new THREE.PMREMGenerator(renderer);
let env = null, envAt = -9;

const seaU = { far: null, up: null, sun: null, power: { value: 1 }, dark: { value: 0 } };
let resun = true, clock = 18.5, autoTime = false, nightNow = 1;
const mixc = (a, b, t) => new THREE.Color(a).lerp(new THREE.Color(b), t);
function setTime(t) {
  clock = (t + 24) % 24;
  const a = (clock - 6) / 12 * Math.PI, e = Math.sin(a), u = sky.material.uniforms;
  u.sunDir.value.set(Math.cos(a), e, .35 + .1 * e).normalize();
  const day = smoothstep(e, .02, .35), dusk = smoothstep(e, -.28, -.02) * (1 - day);
  u.day.value = day; u.dusk.value = dusk;
  nightNow = U.uNight.value = 1 - smoothstep(e, -.05, .22);
  for (const [m, base, keep] of night) m.emissiveIntensity = base * lerp(keep, 1, nightNow);
  const up = e > -.02;
  sun.userData.dir = up ? u.sunDir.value.clone() : V(-u.sunDir.value.x, .75, -u.sunDir.value.z).normalize();
  sun.userData.dir.y = Math.max(sun.userData.dir.y, .12);
  sun.color.copy(up ? mixc(0xff8040, 0xfff0dc, smoothstep(e, .03, .4)) : new THREE.Color(0x7d92d8));
  sun.intensity = up ? 8.2 * smoothstep(e, -.02, .3) : .35 * smoothstep(-e, .02, .2);
  sunNear.color.copy(sun.color); sunNear.intensity = sun.intensity;
  resun = true;
  U.uSun.value.copy(sun.userData.dir); U.uSunC.value.copy(sun.color).multiplyScalar(sun.intensity * .6);
  hemi.color.copy(mixc(mixc(0x3b4474, 0xb58ab0, dusk), 0xbcd8ff, day));
  hemi.groundColor.copy(mixc(0x1c1a22, 0x6b6450, day));
  hemi.intensity = lerp(.5, .62, day);      // by day the open sky lights the shade too
  scene.environmentIntensity = 1;
  scene.fog.color.copy(mixc(mixc(0x181a2b, 0x74536b, dusk), 0xa9bfd3, day));
  renderer.toneMappingExposure = lerp(lerp(2.1, 1.9, dusk), 1.2, day);
  {      // thick at dawn, nearly gone by late morning, back after sunset
    const c = mixc(mixc(0x23263c, 0x8a5f6c, dusk), 0xc9d6e2, day), dawn = Math.exp(-(((clock - 6.6) / 1.5) ** 2)), eve = smoothstep(clock, 16.5, 19) + 1 - smoothstep(clock, 2, 5);
    MIST.uMist.value.w = MISTS[mistLevel][1]; MIST.uMist.value.x = SEA ? 0 : MISTS[mistLevel][0] * (.0011 + .0085 * dawn + .0045 * Math.min(eve, 1) + .002 * smoothstep(clock, 2, 5) * (1 - smoothstep(clock, 7, 9.5)));
    Object.assign(MIST.uMistC.value, { x: c.r, y: c.g, z: c.b }); Object.assign(MIST.uMistS.value, { x: u.sunDir.value.x, y: u.sunDir.value.y, z: u.sunDir.value.z, w: e > -.15 ? lerp(1.5, .5, day) * smoothstep(e, -.15, .05) : 0 });
  }
  bloom.strength = lerp(.06, .34, nightNow); $('lantern').disabled = !SEA && nightNow < .12;      // sky lanterns are let go after dark
  if (SEA) {
    const k = seaLook(day, dusk);
    u.far.value.copy(k.far); u.up.value.copy(k.up); u.sun.value.copy(k.sun).multiplyScalar(.35 + k.power * .16); seaU.power.value = k.power; seaU.dark.value = 1 - day;
    scene.fog.color.copy(k.far); sun.userData.dir.y = Math.max(sun.userData.dir.y, .75); sun.userData.dir.normalize();      // refraction: from down here the sun always stands high
    u.sunDir.value.copy(sun.userData.dir); U.uSun.value.copy(sun.userData.dir);
    for (const l of [sun, sunNear]) { l.color.copy(k.sun); l.intensity = k.power * .85; }
    U.uSunC.value.copy(k.sun).multiplyScalar(k.power * .5); U.uNight.value = Math.max(.4, nightNow);
    hemi.color.copy(k.up); hemi.groundColor.copy(k.far); hemi.intensity = lerp(.7, 1.1, day); scene.environmentIntensity = 1; renderer.toneMappingExposure = lerp(2.1, 1.75, day); bloom.strength = .22;
  }
  if (Math.abs(clock - envAt) > .2) {        // re-bake sky reflections only when the sky has visibly changed
    envAt = clock;
    skyOnly.add(sky); u.bake.value = 1;
    const next = pmrem.fromScene(skyOnly, 0, 1, 6000);
    scene.add(sky); u.bake.value = 0;
    env?.dispose(); env = next;
    scene.environment = env.texture;
  }
  $('hh').textContent = `${String(Math.floor(clock)).padStart(2, '0')}:${String(Math.floor(clock % 1 * 60)).padStart(2, '0')}`;
  if (document.activeElement !== $('clock')) $('clock').value = clock;
  $('clock').setAttribute('aria-valuetext', $('hh').textContent); { const u = $('when').querySelector('use'), i = '#i-' + (nightNow > .75 ? 'moon' : nightNow > .12 ? 'dusk' : 'sun'); if (u.getAttribute('href') !== i) u.setAttribute('href', i); }
}

// ---------- loading ----------
const loader = () => new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).register(p => { p.textureLoader = new THREE.TextureLoader(); return { name: 'img-textures' }; });      // decode pictures through <img>: hosts with a strict content policy block fetch() of blob: addresses
const FILES = ['city.glb', 'towers.glb', 'movers.glb', 'scene.json', 'folk.glb'];
let got = 0, total = 0;
async function fetchAll(files, sizes) {
  total += files.reduce((a, f) => a + sizes[f], 0);
  return Promise.all(files.map(async f => {
    const r = await fetch('assets/' + f);
    if (!r.ok) throw Error(f + ' ' + r.status);
    const parts = [], rd = r.body.getReader();
    for (;;) {
      const { done, value } = await rd.read();
      if (done) break;
      parts.push(value); got += value.length;
      const p = Math.min(99, Math.round(got / total * 100));
      if (p !== loading.p) { loading.p = p; goLabel(); }
    }
    return new Blob(parts).arrayBuffer();
  }));
}
/** Both themes start from the same city, so it loads while the visitor is still choosing. */
async function loadAll() {
  const sizes = await (await fetch('assets/sizes.json')).json(), text = b => JSON.parse(new TextDecoder().decode(b));
  const base = fetchAll(FILES, sizes); base.catch(() => {});      // reported by the await below
  await themeReady;
  const extra = SEA ? fetchAll(['sea.glb', 'sea.json'], sizes) : [], bufs = [...await base, ...await extra];
  loading.p = 100; goLabel();
  const L = loader();
  const [city, towers, movers, folk, sea] = await Promise.all([bufs[0], bufs[1], bufs[2], bufs[4], bufs[5]].map(b => b && L.parseAsync(b, '')));
  // the movements become one picture per person
  const { folk: list, bones, rows } = folk.asset.extras; folk.rows = [...rows, bones];
  folk.list = await Promise.all(list.map(async f => {
    const a = (await folk.parser.getDependency('accessor', f.moves)).array, t = new THREE.DataTexture(a, bones * 3, a.length / bones / 12, THREE.RGBAFormat, THREE.FloatType); t.needsUpdate = true;
    return { ...f, moves: { value: t } };
  }));
  return { folk, city: city.scene, towers: towers.scene, movers: movers.scene, data: text(bufs[3]), sea: sea?.scene, seaData: SEA && text(bufs[6]) };
}

// plain-coloured parts share two materials through vertex colours, so a person or a stall is one draw instead of ten
const FLAT = { matte: new THREE.MeshStandardMaterial({ name: 'matte', vertexColors: true, roughness: .78, side: THREE.DoubleSide }), gloss: new THREE.MeshStandardMaterial({ name: 'p_gloss', vertexColors: true, roughness: .24, metalness: .15, side: THREE.DoubleSide }) };
const flatKind = m => m.map || m.transparent || m.emissiveMap || m.emissive.getHex() || /^f_e0b020|water/.test(m.name) ? null : /^p_|canopy|^white|darkmetal|stone/.test(m.name) ? 'gloss' : 'matte';
const flatCache = new Map();
/** Light a crown of leaves as one soft volume: normals point out from its middle, and the inside is darker. */
function crown(g) {
  g.computeBoundingBox();
  const c = g.boundingBox.getCenter(V()), h = g.boundingBox.getSize(V()).multiplyScalar(.5), p = g.attributes.position, nr = g.attributes.normal, n = p.count, N = new Float32Array(n * 3), C = new Float32Array(n * 3);
  const tall = h.y > 9, wide = Math.max(h.x, h.z) > 9 && !tall, d = V(), o = V();
  for (let i = 0; i < n; i++) {
    d.fromBufferAttribute(p, i).sub(c); o.fromBufferAttribute(nr, i);
    const r = Math.hypot(d.x / (h.x + .01), d.y / (h.y + .01), d.z / (h.z + .01));
    let ao = lerp(.42, 1.08, smoothstep(r, .25, .95)) * lerp(.78, 1.08, smoothstep(d.y / (h.y + .01), -1, .7));
    if (tall) { d.y = 0; d.normalize().multiplyScalar(1).addScaledVector(o, .45); d.y += .35; ao = 1; }      // ivy on a tower faces away from it
    else if (wide) { d.copy(o).multiplyScalar(.5); d.y = Math.abs(d.y) + .7; ao = .95; }      // long hedges and rows of plants
    else { d.set(d.x / h.x, d.y / h.y + .35, d.z / h.z).normalize().addScaledVector(o, .3); }
    d.normalize().toArray(N, i * 3); C[i * 3] = C[i * 3 + 1] = C[i * 3 + 2] = ao;
  }
  g.setAttribute('normal', new THREE.BufferAttribute(N, 3)); g.setAttribute('color', new THREE.BufferAttribute(C, 3));
}
/** The primitives of one glTF mesh, with its plain-coloured ones fused. */
function parts(meshes) {
  const key = meshes[0].geometry.uuid;
  if (flatCache.has(key)) return flatCache.get(key);
  const out = [], fuse = { matte: [], gloss: [] };
  for (const { geometry: g, material: m } of meshes) {
    if (!g.attributes.uv) g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 2), 2));
    const k = flatKind(m);
    if (/^leaf/.test(m.name)) crown(g);
    if (!k) { out.push({ g, m }); continue; }
    const n = g.attributes.position.count, c = new Float32Array(n * 3), f = new THREE.BufferGeometry();
    for (let i = 0; i < n; i++) m.color.toArray(c, i * 3);
    for (const a of ['position', 'normal', 'uv']) f.setAttribute(a, g.attributes[a]);
    f.setIndex(g.index); f.setAttribute('color', new THREE.BufferAttribute(c, 3));
    fuse[k].push(f);
  }
  for (const k in fuse) if (fuse[k].length) out.push({ g: mergeGeometries(fuse[k].map(f => f.index.array instanceof Uint32Array ? f : f.setIndex(new THREE.BufferAttribute(new Uint32Array(f.index.array), 1)))), m: FLAT[k] });
  out.forEach(p => setup(p.m));
  flatCache.set(key, out);
  return out;
}
/** glTF meshes with several materials load as a Group of primitives; visit each such unit once. */
function units(root, fn) {
  root.traverse(o => { if (o.isMesh && (o.parent === root || !o.parent.isGroup || o.parent.children[0] === o)) { const g = o.parent !== root && o.parent.isGroup; fn(g ? o.parent.children.filter(c => c.isMesh) : [o], g ? o.parent.name : o.name); } });
}

const NOCOLLIDE = /^(Tree_|Palm|HillTree|Coral|Kelp|HangingGreen|Rubble|CityTrees|CityFabric|Mountains|SoiPoles|Fields|Sign_|Tung|LightStrings|Lotus)/;
let bvh, lawn;      // lawn: which collision triangles are grass
const vendors = [], falls = [];
const distant = [], CELL = 200, cellOf = (x, z) => Math.floor(x / CELL) + ',' + Math.floor(z / CELL);
/** Cut a big one-off mesh into map cells so that what is out of view is skipped. */
function split(g) {
  g.computeBoundingBox();
  const b = g.boundingBox, p = g.attributes.position, ix = g.index;
  if (b.max.x - b.min.x < 150 && b.max.z - b.min.z < 150 || ix.count < 3000) return [{ g, cell: cellOf((b.min.x + b.max.x) / 2, (b.min.z + b.max.z) / 2) }];
  const by = new Map();
  for (let i = 0; i < ix.count; i += 3) {
    const a = ix.getX(i), k = Math.floor(p.getX(a) / 220) + ',' + Math.floor(p.getZ(a) / 220);
    (by.get(k) || by.set(k, []).get(k)).push(a, ix.getX(i + 1), ix.getX(i + 2));
  }
  return [...by].map(([k, tri]) => {
    const map = new Map(), idx = tri.map(v => { let n = map.get(v); if (n === undefined) map.set(v, n = map.size); return n; }), o = new THREE.BufferGeometry();
    for (const [name, at] of Object.entries(g.attributes)) {
      const arr = new at.array.constructor(map.size * at.itemSize);
      for (const [v, n] of map) for (let c = 0; c < at.itemSize; c++) arr[n * at.itemSize + c] = at.array[v * at.itemSize + c];
      o.setAttribute(name, new THREE.BufferAttribute(arr, at.itemSize, at.normalized));
    }
    o.setIndex(new THREE.BufferAttribute(new Uint32Array(idx), 1));
    return { g: o, cell: 's' + k };
  });
}
/** Repeated meshes become instances, one-off meshes are merged by material, and solid ones feed the collision tree. */
function batch(roots) {
  if (SEA) {      // no water surface at the bottom of the sea: silt fills the moat and the ponds
    let sand; const pools = [], air = [];
    for (const r of roots) r.traverse(o => { if (o.isMesh) { if (o.material.name === 'sand') sand = o.material; else if (o.material.name === 'water') pools.push(o); else if (o.material.name === 'fall') air.push(o); } });
    if (!sand) throw Error('no sand in sea.glb');
    for (const o of pools) o.material = sand;
    for (const o of air) o.removeFromParent();      // nothing falls through water
  }
  const inst = new Map(), solid = [];
  for (const root of roots) {
    root.updateMatrixWorld(true);
    units(root, (meshes, name) => {
      if (!NOCOLLIDE.test(name)) solid.push(...meshes.filter(o => !/^leaf|spark|bulb|flower|orchid|pinkbloom|^palm|fall|water|signtext|^drift|^tin/.test(o.material.name)));
      for (const o of meshes) if (o.material.name === 'fall') falls.push(new THREE.Box3().setFromObject(o).getCenter(V()));
      const kind = /^Parked/.test(name) ? 'cars' : '', seen = /^HillTree/.test(name);      // trees on the hills are seen from anywhere; the same trees in gardens and fields are not
      for (const p of parts(meshes)) { const k = p.g.uuid + seen; (inst.get(k) || inst.set(k, { ...p, kind, seen, list: [] }).get(k)).list.push(meshes[0]); }
    });
  }
  const single = new Map();
  for (const { g, m, kind, seen, list } of inst.values()) {
    if (list.length < 3) {
      for (const o of list) for (const c of split(g.clone().applyMatrix4(o.matrixWorld))) {
        const k = m.uuid + kind + c.cell; (single.get(k) || single.set(k, { m, kind, gs: [] }).get(k)).gs.push(c.g);
      }
    } else {
      const cells = new Map();
      for (const o of list) { const k = cellOf(o.matrixWorld.elements[12], o.matrixWorld.elements[14]); (cells.get(k) || cells.set(k, []).get(k)).push(o); }
      for (const part of cells.values()) {
        const im = new THREE.InstancedMesh(g, m, part.length);
        part.forEach((o, i) => im.setMatrixAt(i, o.matrixWorld));
        im.computeBoundingSphere();
        g.computeBoundingSphere();
        if (g.boundingSphere.radius < 9 && !seen) im.userData.far = g.boundingSphere.radius < 4 ? SEA && g.boundingSphere.radius < 1.7 ? 65 : 130 : 420;      // small things vanish into the haze
        finish(im, kind);
      }
    }
  }
  for (const { m, kind, gs } of single.values()) finish(new THREE.Mesh(gs.length > 1 ? mergeGeometries(gs) : gs[0], m), kind);
  function finish(o, kind) {
    if (kind) still[kind].push(o);
    const n = o.material.name;
    o.castShadow = !o.material.transparent && !/aqua|water|road|forest|soil|spark|bulb/.test(n);
    o.receiveShadow = true;
    if (o.material.userData.depth) o.customDepthMaterial = o.material.userData.depth;
    o.matrixAutoUpdate = false;
    if (o.userData.far) distant.push(o);
    scene.add(o);
  }
  // collision: triangles near the places people can reach
  const tri = [], green = [], v = [V(), V(), V()];
  for (const o of solid) {
    const p = o.geometry.attributes.position, ix = o.geometry.index;
    for (let i = 0; i < ix.count; i += 3) {
      for (let k = 0; k < 3; k++) v[k].fromBufferAttribute(p, ix.getX(i + k)).applyMatrix4(o.matrixWorld);
      const hill = Math.max(v[0].z, v[1].z, v[2].z) < -285;
      if (Math.min(v[0].x, v[1].x, v[2].x) > 420 || Math.max(v[0].x, v[1].x, v[2].x) < -260 || Math.min(v[0].z, v[1].z, v[2].z) > 160 || Math.max(v[0].z, v[1].z, v[2].z) < -505) continue;
      if (Math.min(v[0].y, v[1].y, v[2].y) > (hill ? 78 : 64)) continue;
      for (const q of v) tri.push(q.x, q.y, q.z);
      green.push(o.material.name === 'grass');
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(tri), 3));
  bvh = new MeshBVH(g, { maxDepth: 64 }); lawn = green;
}

// ---------- grass blades around the visitor, planted only where the ground is lawn ----------
const PLOT = 8, plots = new Map(), UP = V(0, 1, 0);
let tuft = null;
function makeTuft() {
  const p = [], nn = [], c = [], ix = [];
  for (let i = 0; i < 26; i++) {
    const a = rnd(0, TAU), r = Math.sqrt(Math.random()) * .27, h = rnd(.05, .15), w = rnd(.004, .0075), lean = rnd(.02, .10), x = Math.cos(a) * r, z = Math.sin(a) * r, t = rnd(0, TAU), k = p.length / 3, dry = Math.random() < .12;
    [[0, 1], [.45, .85], [.8, .5]].forEach(([y, s]) => { for (const q of [-1, 1]) p.push(x + Math.cos(t) * w * s * q - Math.sin(t) * lean * y * y, y * h, z + Math.sin(t) * w * s * q + Math.cos(t) * lean * y * y); });
    p.push(x - Math.sin(t) * lean, h, z + Math.cos(t) * lean);
    for (let j = 0; j < 7; j++) { const y = j === 6 ? 1 : [0, .45, .8][j >> 1], s = .55 + .75 * y; nn.push(-Math.sin(t) * .35, .9, Math.cos(t) * .35); c.push(...(dry ? [.46, .40, .15] : [.20, .40, .060]).map(q => q * s)); }
    ix.push(k, k + 1, k + 2, k + 1, k + 3, k + 2, k + 2, k + 3, k + 4, k + 3, k + 5, k + 4, k + 4, k + 5, k + 6);
  }
  const g = new THREE.BufferGeometry(), f = (n, a) => g.setAttribute(n, new THREE.BufferAttribute(new Float32Array(a), 3));
  f('position', p); f('normal', nn); f('color', c); g.setIndex(ix);
  const m = new THREE.MeshStandardMaterial({ name: 'blades', vertexColors: true, roughness: .7, side: THREE.DoubleSide, envMapIntensity: .5 });
  patch(m, { blade: 1, lawn: 1 });
  tuft = { g, m };
}
/** Plant one missing plot per frame, nearest first, and drop those left behind. */
function grow() {
  const R = U.uGrow.value, c = camera.position;
  if (!R || c.y > 14) { for (const o of plots.values()) if (o) o.visible = false; return; }
  if (!tuft) makeTuft();
  const ci = Math.floor(c.x / PLOT), cj = Math.floor(c.z / PLOT), s = Math.ceil(R / PLOT); let best = null, bd = R + PLOT * .7;
  for (let i = -s; i <= s; i++) for (let j = -s; j <= s; j++) {
    const k = (ci + i) + ',' + (cj + j); if (plots.has(k)) continue;
    const d = Math.hypot((ci + i + .5) * PLOT - c.x, (cj + j + .5) * PLOT - c.z); if (d < bd) { bd = d; best = [k, ci + i, cj + j]; }
  }
  for (const [k, o] of plots) { const [i, j] = k.split(','), d = Math.hypot((+i + .5) * PLOT - c.x, (+j + .5) * PLOT - c.z); if (o) o.visible = d < R + PLOT; if (d > R * 2.2) { if (o) { scene.remove(o); o.dispose(); } plots.delete(k); } }
  if (!best) return;
  const spot = [], P = PLOT * PLOT * 11;
  for (let i = 0; i < P; i++) {
    const x = (best[1] + Math.random()) * PLOT, z = (best[2] + Math.random()) * PLOT, h = hit(x, .9, z, DOWN, 1.2);
    if (i === 60 && !spot.length) break;      // plain pavement: do not test the rest
    if (h && lawn[Math.floor(h.face.a / 3)] && !hit(x, h.point.y + .04, z, UP, 2.6)) spot.push(x, h.point.y - .01, z);
  }
  let o = null;
  if (spot.length) {
    o = new THREE.InstancedMesh(tuft.g, tuft.m, spot.length / 3);
    for (let i = 0; i < o.count; i++) o.setMatrixAt(i, M.compose(T1.fromArray(spot, i * 3), Q.setFromAxisAngle(UP, rnd(0, TAU)), S1.setScalar(rnd(.65, 1.25))));
    o.receiveShadow = true; o.layers.set(1); o.computeBoundingSphere(); scene.add(o);
  }
  plots.set(best[0], o);
}

function glowMap(lights) {
  const { w, h } = GLOW, a = new Float32Array(w * h * 4);      // the fourth number is the height the lamps stand on
  for (const [x, y, z, watt, r, g, b] of lights) {
    if (y > 20 && z > -285) continue;
    const cx = (x - GLOW.x) / GLOW.w * w, cy = (z - GLOW.z) / GLOW.h * h, R = 34, power = watt > 9000 && z < -285 ? watt * .3 : watt;
    for (let j = Math.max(0, cy - R | 0); j < Math.min(h, cy + R); j++) for (let i = Math.max(0, cx - R | 0); i < Math.min(w, cx + R); i++) {
      const d2 = (i - cx) ** 2 + (j - cy) ** 2, f = Math.max(0, 1 - d2 / R / R) ** 2 * power / (48 * (d2 + 9)), k = (j * w + i) * 4;
      a[k] += r * f; a[k + 1] += g * f; a[k + 2] += b * f; if (z < -285 && f > 0) a[k + 3] = Math.max(a[k + 3], y - 3.5);
    }
  }
  const half = new Uint16Array(a.length);
  for (let i = 0; i < a.length; i++) half[i] = THREE.DataUtils.toHalfFloat(i % 4 === 3 ? a[i] : Math.min(a[i], 5));
  const t = new THREE.DataTexture(half, w, h, THREE.RGBAFormat, THREE.HalfFloatType);
  t.minFilter = t.magFilter = THREE.LinearFilter;
  t.needsUpdate = true;
  U.uGlow.value = t;
}

/** Mist where the waterfalls hit their basins. */
function spray(feet) {
  const n = 90, at = [], dice = [], g = new THREE.BufferGeometry();
  for (const f of feet) for (let i = 0; i < n; i++) { at.push(...f); dice.push(rnd(-1, 1), Math.random(), rnd(-1, 1)); }
  g.setAttribute('position', new THREE.Float32BufferAttribute(at, 3)); g.setAttribute('dice', new THREE.Float32BufferAttribute(dice, 3));
  scene.add(new THREE.Points(g, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { uTime: U.uTime, uSunC: U.uSunC, px: U.px },
    vertexShader: `uniform float uTime,px;attribute vec3 dice;varying float a;void main(){float l=fract(uTime*(.32+.2*fract(dice.y*7.))+dice.y);
      vec4 q=modelViewMatrix*vec4(position+vec3(dice.x*(1.8+l*2.6),.3+l*(1.2+2.6*fract(dice.y*13.)),dice.z*(1.2+l*2.6)),1.);a=smoothstep(0.,.15,l)*(1.-l);gl_Position=projectionMatrix*q;gl_PointSize=min(px*(.9+2.2*l)/-q.z,220.);}`,
    fragmentShader: `uniform vec3 uSunC;varying float a;void main(){float r=length(gl_PointCoord-.5)*2.;gl_FragColor=vec4(uSunC*.16+vec3(.07,.08,.10),a*.20*pow(max(1.-r,0.),1.5));}` })));
}

// ---------- moving things ----------
class Path {
  constructor(pts, loop = false) {
    this.p = loop ? [...pts, pts[0]] : pts; this.loop = loop; this.d = [0];
    for (let i = 1; i < this.p.length; i++) this.d.push(this.d[i - 1] + this.p[i].distanceTo(this.p[i - 1]));
    this.len = this.d.at(-1);
  }
  at(s, out) {
    s = this.loop ? ((s % this.len) + this.len) % this.len : clamp(s, 0, this.len);
    let a = 0, b = this.d.length - 1;
    while (b - a > 1) { const m = a + b >> 1; this.d[m] <= s ? a = m : b = m; }
    return out.lerpVectors(this.p[a], this.p[b], (s - this.d[a]) / (this.d[b] - this.d[a] || 1));
  }
  /** Position plus a smoothed heading, so sharp corners turn gradually. */
  pose(s, pos, dir, soft = 2) { this.at(s, pos); return dir.subVectors(this.at(s + soft, T1), this.at(s - soft, T2)).normalize(); }
}
const T1 = V(), T2 = V(), M = new THREE.Matrix4(), Q = new THREE.Quaternion(), E = new THREE.Euler(0, 0, 0, 'YZX'), S1 = V();
const curve = (pts, n) => new Path(new THREE.CatmullRomCurve3(pts, true, 'centripetal').getPoints(n).slice(0, -1), true);

/** All copies of one moving model. */
const SHOW = { people: true, lanterns: true, cars: true }, still = { cars: [] };      // still: parked scooters
function setShow(kind, on) {
  SHOW[kind] = on; $('o-' + kind).checked = on;
  still[kind]?.forEach(o => o.layers.set(on ? 0 : 31));      // no camera looks at layer 31
  if (kind === 'people' && !on) talk = null, show($('say'), false);
}
const CM = new THREE.Matrix4();
class Fleet {
  constructor(src, n, opt = {}) {
    this.n = n; this.kind = opt.kind;
    this.m = new THREE.InstancedBufferAttribute(new Float32Array(n * 16), 16).setUsage(THREE.DynamicDrawUsage);
    if (opt.folk) this.phase = new THREE.InstancedBufferAttribute(new Float32Array(n * 2), 2).setUsage(THREE.DynamicDrawUsage);
    if (opt.folk) this.tint = new THREE.InstancedBufferAttribute(new Float32Array(n * 3), 3).setUsage(THREE.DynamicDrawUsage);
    if (opt.folk) this.low = this.tint.clone();
    this.parts = [];
    const list = []; src.traverse(o => o.isMesh && list.push(o));
    parts(list).forEach(({ g, m }) => {
      if (opt.patch) { m = m.clone(); patch(m, opt.patch); }
      const bones = x => Object.assign(x, { uMoves: opt.folk.moves });
      if (opt.folk) { m = bones(m.clone()); patch(m, { folk: opt.rows }); g = g.clone(); g.setAttribute('aPhase', this.phase); g.setAttribute('aTop', this.tint); g.setAttribute('aLow', this.low); }
      const im = new THREE.InstancedMesh(g, m, n);
      im.instanceMatrix = this.m; im.frustumCulled = false; im.castShadow = !opt.noShadow; im.receiveShadow = true;
      if (opt.folk) im.customDepthMaterial = bones(depthOf({ folk: opt.rows }));
      im.layers.set(opt.layer || 0);
      this.parts.push(im); scene.add(im);
    });
  }
  set(i, p, yaw, scale = 1, roll = 0, pitch = 0) {
    M.compose(p, Q.setFromEuler(E.set(roll, yaw, pitch)), S1.setScalar(scale)).toArray(this.m.array, i * 16);
  }
  flush(count = this.n) {
    this.m.needsUpdate = true;
    if (this.phase) this.phase.needsUpdate = this.tint.needsUpdate = true;
    if (this.low) this.low.needsUpdate = true;
    for (const p of this.parts) { p.count = count; p.visible = count > 0 && SHOW[this.kind] !== false; }
  }
}
/** Flat soft pictures on the ground: contact shadows, and headlight beams on the road. */
class Decals {
  constructor(n, beam) {
    const c = document.createElement('canvas'), k = c.getContext('2d'); c.width = c.height = 128;
    const g = beam ? k.createRadialGradient(14, 64, 2, 40, 64, 84) : k.createRadialGradient(64, 64, 4, 64, 64, 63);
    if (beam) { g.addColorStop(0, '#fff'); g.addColorStop(.35, '#888'); g.addColorStop(1, '#000'); k.fillStyle = '#000'; k.fillRect(0, 0, 128, 128); k.beginPath(); k.moveTo(4, 50); k.lineTo(124, 6); k.lineTo(124, 122); k.lineTo(4, 78); k.filter = 'blur(6px)'; }
    else { g.addColorStop(0, 'rgba(0,0,0,.9)'); g.addColorStop(.45, 'rgba(0,0,0,.5)'); g.addColorStop(1, 'rgba(0,0,0,0)'); k.rect(0, 0, 128, 128); }
    k.fillStyle = g; k.fill();
    const m = new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3, toneMapped: true, ...(beam ? { blending: THREE.AdditiveBlending, color: 0xffd9a0, fog: false } : { opacity: .62 }) });
    this.im = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), m, n);
    this.im.frustumCulled = false; this.im.layers.set(1); this.im.count = 0; scene.add(this.im); this.k = 0;
  }
  add(p, yaw, sx, sz, ahead = 0) { this.im.setMatrixAt(this.k++, M.compose(T1.set(p.x + Math.cos(yaw) * ahead, p.y + .025, p.z - Math.sin(yaw) * ahead), Q.setFromEuler(E.set(0, yaw, 0)), S1.set(sx, 1, sz))); }
  flush() { this.im.count = this.k; this.im.visible = this.k > 0; this.k = 0; this.im.instanceMatrix.needsUpdate = true; }
}
const face = d => Math.atan2(d.x, d.z);           // people look along +z
const nose = d => Math.atan2(d.z, -d.x);          // vehicles look along -x

const LACE = [[1, 1, 1], [.42, 2.1, 2.2], [.62, 2.7, 1.2], [1.35, 3.7, 2.2], [1.3, 2.9, .75]];      // over pink lace, as in humans.py
const DYES = [[.86, .85, .80], [.10, .16, .30], [.42, .07, .07], [.12, .26, .16], [.55, .38, .10], [.05, .05, .055], [.40, .56, .70], [.62, .30, .36], [.30, .20, .42], [.80, .66, .46]], JEANS = [[1, 1, 1], [1, 1, 1], [.42, .42, .46], [.9, .82, .68]];      // as in humans.py
const oneOf = a => a[Math.floor(Math.random() * a.length)];
const FEMALE = new Set(), MONK = 12;      // as in humans.py: 0 to 11 stroll, 12 is a monk, 13 and 14 sell
const player = { pos: V(56, 1, 27.5), vy: 0, yaw: -1.25, pitch: .06, fly: false, ride: null, ground: true };
const near = { cars: [] }, tick = [], riders = { boat: [], tuk: [], red: [], tram: [], train: [], taxi: [], sub: [] }, walkers = [];
let releaseLantern, seaPaths;

function buildMovers(src, data, sea, seaData, guests) {
  const get = n => src.getObjectByName('M_' + n) || sea.getObjectByName('M_' + n);
  const B = (x, y, z = .06) => V(x, z, -y);
  const pos = V(), dir = V();

  // people
  const tunnel = SEA && new Path(seaData.tunnel.map(p => V(...p)));
  const lanes = SEA ? [[seaData.tunnel.map(p => V(...p)), 1.35, 96]] : [
    [[B(-90, -36.7, .18), B(330, -36.7, .18)], .6, 105], [[B(64, -17), B(123, -17)], 2.6, 26], [[B(76, -10.7), B(112, -10.7)], 1.4, 24],
    [[B(92, -21), B(92, 23)], 1.5, 20], [[B(-15, -21), B(-15, 22)], 1.8, 14], [[B(-44, 22, .1), B(-15, 19.5, .1), B(20, 19, .1), B(92, 20, .1)], 1.2, 30],
    [data.terrace.map(p => V(...p)), .25, 16],
  ];
  const count = guests.list.map(() => 0), cast = [];      // cast: those who sell, sit or ride
  const person = (v, more) => ({ v, i: count[v]++, size: 1, pos: V(), yaw: 0, ph: rnd(0, 6), stop: 0, stride: guests.list[v].stride, tint: guests.list[v].dye ? oneOf(DYES) : guests.list[v].fem ? oneOf(LACE) : [1, 1, 1], low: oneOf(JEANS), ...more });
  for (const [pts, w_, n] of lanes) {
    const path = new Path(pts);
    for (let i = 0; i < n; i++) {
      const w = person(Math.random() < .04 ? MONK : i % MONK, { path, s: rnd(0, path.len), sgn: Math.random() < .5 ? 1 : -1, off: rnd(-w_, w_), size: rnd(.93, 1.06), cur: 1, ox: 0, oz: 0 });
      w.speed = w.stride * rnd(.84, 1.02); walkers.push(w);
    }
  }
  if (!SEA) {
    ringPath = new Path(data.ring.map(p => V(...p)), true); stair = { ...data.stair, path: new Path(data.stair.path.map(p => V(...p))) };
    for (let i = 0; i < 12; i++) walkers.push(person(i % 3 ? [1, 7, 0, 6, 2, 8, 3, 11][i % 8] : MONK, { path: ringPath, s: i * ringPath.len / 12, sgn: 1, off: 0, cur: 1, ox: 0, oz: 0, speed: .62, calm: 1, met: Infinity, ...(i % 3 ? { tint: [.93, .92, .88], low: [2.2, 2.2, 2.2] } : {}) }));
    for (let i = 0; i < 16; i++) { const w = person(i % 8 ? i % MONK : MONK, { path: stair.path, s: rnd(0, stair.path.len), sgn: i % 2 ? 1 : -1, off: rnd(.6, 3), size: rnd(.93, 1.06), cur: 1, ox: 0, oz: 0 }); w.speed = w.stride * rnd(.5, .7); walkers.push(w); }
  }
  const tables = [];
  if (!SEA) for (const [x, y, z, rot, v, state, goods] of data.cast) {
    if (state < 0) { tables.push({ v, pos: V(x, y, z), yaw: rot }); continue; }
    const w = person(v, { state, pos: V(x, y, z), yaw: rot }); cast.push(w);
    if (goods >= 0) vendors.push(Object.assign(w, { goods }));
  }
  /** The crew of n vehicles of one kind. */
  const crew = (name, fleet, n) => { for (let i = 0; i < n; i++) for (const [x, y, z, v, state, turn = 0] of data.riders[name]) cast.push(person(v, { state, on: [fleet, i], seat: new THREE.Matrix4().makeRotationY(turn - Math.PI / 2).setPosition(x, y, z) })); };
  const makeFolk = () => count.map((n, v) => n && ['Folk', 'FolkFar'].map((k, far) => new Fleet(guests.scene.getObjectByName('M_' + k + v), n, { folk: guests.list[v], rows: guests.rows, layer: far, kind: 'people' })));
  let folk;
  guests.list.forEach((g, v) => g.fem && FEMALE.add(v));
  const view = V(), feet = new Decals(walkers.length + (data.cast?.length || 0));
  /** Draws one person this frame, if they can be seen. */
  function draw(w, state, m) {
    const d2 = w.pos.distanceToSquared(camera.position), ahead = (w.pos.x - camera.position.x) * view.x + (w.pos.z - camera.position.z) * view.z;
    if (d2 > (m ? 140 : 220) ** 2 || ahead < -6 && Math.abs(view.y) < .7) return;      // too small to see, or behind the visitor
    const f = folk[w.v][+(d2 > [3, [6, 10, 15, 18][quality], 30][detail] ** 2)], i = f.k = (f.k ?? -1) + 1;
    if (m) m.toArray(f.m.array, i * 16); else f.set(i, w.pos, w.yaw, w.size);
    if (d2 < 3600 && !m && w.state !== 2 && SHOW.people) feet.add(w.pos, w.yaw, .72, .62);
    f.phase.array[i * 2] = w.ph; f.phase.array[i * 2 + 1] = state;
    f.tint.array.set(w.tint, i * 3); f.low.array.set(w.low, i * 3);
  }
  /** People keep out of one another: each is eased aside, and two who meet head on pass left and right. */
  const NEARBY = .72, BIN = 2, bins = new Map();
  function giveWay(dt) {
    bins.clear();
    for (const w of walkers) { const k = Math.floor(w.pos.x / BIN) * 4096 + Math.floor(w.pos.z / BIN); (bins.get(k) || bins.set(k, []).get(k)).push(w); w.ox *= 1 - Math.min(1, dt * .8); w.oz *= 1 - Math.min(1, dt * .8); }
    for (const w of walkers) for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) for (const u of bins.get((Math.floor(w.pos.x / BIN) + i) * 4096 + Math.floor(w.pos.z / BIN) + j) || []) {
      if (u === w || Math.abs(u.pos.y - w.pos.y) > 1.5) continue;
      const ax = w.pos.x - u.pos.x, az = w.pos.z - u.pos.z, d = Math.hypot(ax, az), room = NEARBY + .5;
      if (d >= room) continue;
      const k = (room - d) * (d < NEARBY ? Math.min(.5, dt * 14) : dt * 1.5) / Math.max(d, .05);
      w.ox += (ax - az * .7) * k; w.oz += (az + ax * .7) * k;
    }
    for (const w of walkers) { const d = Math.hypot(w.ox, w.oz); if (d > .5) { w.ox *= .5 / d; w.oz *= .5 / d; } }
  }
  const bow = (w, t, dt) => { w.wai = clamp((w.wai || 0) + (w.waiTo > t && !(w.cur > .12) ? dt : -dt) * 2.6, 0, 1); return w.wai > .01 ? -smoothstep(w.wai, 0, 1) : 0; };
  tick.push((dt, t) => {
    camera.getWorldDirection(view); giveWay(Math.min(dt, .05));
    for (const w of walkers) {
      const want = w.stop > t || !w.calm && Math.sin(t * .21 + w.ph * 3) > .93 ? 0 : 1;      // now and then people pause to look around
      w.cur += (want - w.cur) * Math.min(1, dt * 6);
      w.s += w.sgn * w.speed * w.cur * dt;
      if (!w.path.loop && (w.s < 0 || w.s > w.path.len)) { w.sgn *= -1; w.s = clamp(w.s, 0, w.path.len); w.off = -w.off; }
      w.path.pose(w.s, pos, dir, 1).multiplyScalar(w.sgn);
      w.pos.set(pos.x + dir.z * w.off * w.sgn + w.ox, pos.y, pos.z - dir.x * w.off * w.sgn + w.oz);
      if (!player.fly && !player.ride) {
        const ax = w.pos.x - player.pos.x, az = w.pos.z - player.pos.z, d = Math.hypot(ax, az);
        if (d < 1 && Math.abs(w.pos.y - player.pos.y) < 2) { const k = (1 - d) / Math.max(d, .05); w.pos.x += ax * k; w.pos.z += az * k; }
      }
      const goal = w.stop > t ? Math.atan2(player.pos.x - w.pos.x, player.pos.z - w.pos.z) : face(dir) + (want ? 0 : Math.sin(t * .7 + w.ph) * .8);
      w.yaw += Math.atan2(Math.sin(goal - w.yaw), Math.cos(goal - w.yaw)) * Math.min(1, dt * 5);
      w.ph += w.speed * w.cur * dt * 6.2832 / w.stride / w.size;
      draw(w, bow(w, t, dt) || w.cur);
    }
  });
  /** Runs after the vehicles, so that a crew sits where its vehicle is in this very frame. */
  const finish = () => {
    folk = makeFolk();
    if (tables.length) {      // goods on the stalls: fine ones close by, plain ones further off
      const heaps = Array.from({ length: 8 }, (_, v) => ['Goods', 'GoodsFar'].map((k, far) => new Fleet(get(k + v), tables.filter(g => g.v === v).length, { layer: far }))), k = heaps.map(() => [0, 0]);
      tick.push(() => {
        k.forEach(q => q.fill(0));
        for (const g of tables) { const d2 = g.pos.distanceToSquared(camera.position), far = +(d2 > [6, 14, 24][detail] ** 2); if (d2 < 130 ** 2) heaps[g.v][far].set(k[g.v][far]++, g.pos, g.yaw); }
        heaps.forEach((h, v) => h.forEach((f, far) => f.flush(k[v][far])));
      });
    }
    tick.push((dt, t) => {
      for (const w of cast) {
        if (!w.on) { draw(w, w.state || bow(w, t, dt)); continue; }
        if (SHOW[w.on[0].kind] === false) continue;
        CM.fromArray(w.on[0].m.array, w.on[1] * 16).multiply(w.seat); w.pos.setFromMatrixPosition(CM); draw(w, w.state, CM);
      }
      for (const pair of folk) if (pair) for (const f of pair) { f.flush((f.k ?? -1) + 1); f.k = -1; }
      feet.flush();
    });
  };

  if (SEA) {
    monorail();
    Object.assign(seaU, { far: sky.material.uniforms.far, up: sky.material.uniforms.up, sun: sky.material.uniforms.sun });
    seaPaths = seaLife({ Fleet, curve, tick, riders, scene, get, tunnel, look: seaU });
    const at = (x, y, z) => V(x, z, -y), water = seaWater(scene, U, seaU, [at(25, -14, 5), at(52, -40, 5), at(97, -38, 5), at(112, -37.5, 5), at(36, -40, 5), at(14, -27, 0), at(66, -26, 2), at(80, -9, 1), at(-46, 15, 1), at(-22, 44, 1), at(120, -20, 2), at(150, -36, 2), at(4, -20, 0), at(-10, 30, 1)]);
    releaseLantern = () => { camera.getWorldDirection(T1); water.breathe(T2.copy(camera.position).addScaledVector(T1, 1.6).add(T1.set(0, -.55, 0))); blow(); };
    tick.push(dt => water.tick(dt));
    return finish();
  }

  // road traffic: keeps its distance, obeys the two junction lights, and stops for the visitor
  const kinds = ['Car0', 'Car1', 'Car2', 'Car3', 'Car4', 'TukTuk', 'ScooterA', 'ScooterB', 'Songthaew', 'Tram'], LEN = [5, 5, 5, 5, 5, 4.2, 2.4, 2.4, 5.6, 8];
  const road = [];
  const addLane = (a, b, stops, ew, n) => {
    const path = new Path([a, b]), cars = [];
    for (let i = 0; i < n; i++) cars.push({ path, s: ew && i % 15 === 7 ? 340 + i * 9 : (i + rnd(.1, .6)) * path.len / n, v: 8, top: i % 15 === 7 ? 7.5 : rnd(8, 12),
      k: i % 15 === 7 ? 9 : i % 5 === 2 ? 8 : Math.random() < .45 ? Math.floor(rnd(0, 5)) : Math.floor(rnd(5, 8)), pos: V(), yaw: 0 });
    road.push({ path, cars, stops, ew });
  };
  addLane(B(-420, -26.5), B(540, -26.5), [-128 + 420 - 10, 253 + 420 - 10], true, 30);
  addLane(B(540, -31.6), B(-420, -31.6), [540 - 253 - 10, 540 + 128 - 10], true, 30);
  Object.assign(road[0], { back: 1, turnAt: 420 + 226 }); Object.assign(road[1], { back: 0, turnAt: 540 + 112 });
  for (const x of [-128, 253]) {
    addLane(B(x - 2.5, -240), B(x - 2.5, 440), [240 - 29 - 9], false, 14);
    addLane(B(x + 2.5, 440), B(x + 2.5, -240), [440 + 29 - 9], false, 14);
  }
  const kc = Array(10).fill(0), byKind = { 5: riders.tuk, 8: riders.red, 9: riders.tram };
  road.forEach(l => l.cars.forEach(c => { near.cars.push(c); c.kind = c.k === 5 ? 'tuk' : c.k === 6 || c.k === 7 ? 'scooter' : 'car'; c.i = kc[c.k]++; if (l.ew) byKind[c.k]?.push(c); }));
  const cars = kinds.map((k, i) => kc[i] && new Fleet(get(k), kc[i], { kind: 'cars' }));
  // wheels turn by the distance driven, but never so far in one frame that the spokes seem to run backwards
  const hubs = kinds.map(k => data.wheels[k]), rims = {}, SPIN = new THREE.Matrix4(), CAR = new THREE.Matrix4();
  hubs.forEach((h, k) => h.forEach(q => { const r = rims[q[3]] ??= { n: 0 }; q[4] = r.n; r.n += kc[k]; }));      // each hub owns a run of copies, one per vehicle of its kind
  for (const n in rims) if (rims[n].n) rims[n].fleet = new Fleet(get(n), rims[n].n, { noShadow: 1, kind: 'cars' });
  ['TukTuk', 'Scooter', 'ScooterRed', 'Songthaew', 'Tram'].forEach((n, i) => crew(n, cars[5 + i], kc[5 + i]));
  const under = new Decals(100), beams = new Decals(100, true), turning = [];
  tick.push((dt, t) => {
    const ph = t % 26, go = ew => ew ? ph < 14 : ph > 16 && ph < 24;
    for (const l of road) {
      l.cars.sort((a, b) => a.s - b.s);
      l.cars.forEach((c, i) => {
        const nx = l.cars[(i + 1) % l.cars.length];
        let gap = nx.s - c.s + (i === l.cars.length - 1 ? l.path.len : 0) - (LEN[c.k] + LEN[nx.k]) / 2 - 1.6;
        if (l.cars.length < 2) gap = 99;
        if (!go(l.ew)) for (const s of l.stops) if (s > c.s - .5) gap = Math.min(gap, s - c.s);
        if (!player.ride && !player.fly && player.pos.y < 3) {
          const dx = player.pos.x - c.pos.x, dz = player.pos.z - c.pos.z, d = l.path.p[1].clone().sub(l.path.p[0]).normalize(), along = dx * d.x + dz * d.z;
          if (along > 0 && along < 16 && Math.abs(dx * d.z - dz * d.x) < 1.7) gap = Math.min(gap, along - LEN[c.k] / 2 - 1.7);
        }
        // trams, and the ride the visitor is on, stay on the stretch along the old town: they turn around at each end once the other lane is clear
        if ((c.k === 9 || c === player.ride?.r) && l.back !== undefined && !c.turn && c.s > l.turnAt - 8 && c.s < l.turnAt + 6) {
          if (road[l.back].cars.some(o => Math.abs(o.pos.x - c.pos.x) < 13)) gap = Math.min(gap, l.turnAt + 4 - c.s);
          else if (c.s > l.turnAt) turning.push([l, c]);
        }
        const want = Math.min(c.top, Math.max(0, gap) * .9);
        c.v += clamp(want - c.v, -14 * dt, 3 * dt);
        if (gap < .3) c.v = 0;
        if (c.turn) c.v = Math.min(c.v, 2.2);
        c.s += c.v * dt;
        if (c.s > l.path.len) c.s -= l.path.len;
        l.path.at(c.s, c.pos); c.dir ??= dir.subVectors(l.path.p[1], l.path.p[0]).normalize().clone();
        c.yaw = nose(c.dir);
        if (c.turn) {      // a city tour turns around at each end of the road
          const u = c.turn.u = Math.min(1, c.turn.u + dt / 3.2), e = smoothstep(u, 0, 1);
          c.pos.z = lerp(c.turn.z, c.pos.z, e); c.pos.x = lerp(c.turn.x, c.pos.x, e) - c.dir.x * Math.sin(e * Math.PI) * 4.5;
          c.yaw += Math.PI * (1 - e); if (u === 1) c.turn = null;
        }
        cars[c.k].set(c.i, c.pos, c.yaw, 1, 0, Math.sin(t * 9 + c.i * 2) * .0025 * c.v / 10);
        CAR.fromArray(cars[c.k].m.array, c.i * 16); c.roll = ((c.roll || 0) + Math.min(c.v * dt / hubs[c.k][0][1], .3)) % TAU;
        for (const [x, y, z, n, from] of hubs[c.k]) SPIN.makeRotationZ(c.roll).setPosition(x, y, z).premultiply(CAR).toArray(rims[n].fleet.m.array, (from + c.i) * 16);
        if (!SHOW.cars || c.pos.distanceToSquared(camera.position) > 14400) return;
        under.add(c.pos, c.yaw, LEN[c.k] * 1.12, c.kind === 'scooter' ? .8 : c.k === 9 ? 2.6 : 2.1);
        if (nightNow > .05) beams.add(c.pos, c.yaw + Math.PI, 11, c.kind === 'scooter' ? 3.6 : 5.6, LEN[c.k] / 2 + 5.2);
      });
    }
    for (const [l, c] of turning.splice(0)) {
      const to = road[l.back]; l.cars.splice(l.cars.indexOf(c), 1); to.cars.push(c);
      c.turn = { u: 0, x: c.pos.x, z: c.pos.z }; c.path = to.path; c.dir = null; c.s = to.path.p[0].distanceTo(T1.set(c.pos.x, to.path.p[0].y, to.path.p[0].z));
    }
    beams.im.material.opacity = 1; beams.im.material.color.set(0xffd9a0).multiplyScalar(.34 * nightNow);
    under.flush(); beams.flush();
    cars.forEach(f => f && f.flush()); for (const n in rims) rims[n].fleet?.flush();
    for (const c of near.cars) c.d = c.pos.distanceToSquared(camera.position);
  });

  // boats circle the moat on two sides of the channel
  const moat = new Path([[-24, -16.2], [-105, -16.2], [-113, -14], [-116.2, -5], [-116.2, 235], [-113, 243], [-105, 246.2], [230, 246.2], [238, 243], [241.2, 235], [241.2, -5], [238, -14], [230, -16.2], [135, -16.2], [131, -14],
    [135, -11.8], [227, -11.8], [235, -9], [236.8, -2], [236.8, 232], [234, 240], [227, 241.8], [-102, 241.8], [-109, 240], [-111.8, 232], [-111.8, -2], [-109, -9], [-102, -11.8], [-25, -11.8], [-22.5, -14]].map(p => B(p[0], p[1], -1.42)), true);
  const boats = new Fleet(get('Boat'), 14); crew('Boat', boats, 14);
  for (let i = 0; i < 14; i++) riders.boat.push({ path: moat, s: i * moat.len / 14, v: 2.4, pos: V(), yaw: 0 });
  tick.push((dt, t) => {
    riders.boat.forEach((b, i) => {
      const own = b === player.ride?.r, gap = (riders.boat[(i + 1) % 14].s - b.s + moat.len) % moat.len, seller = own && vendors.some(v => v.goods > 3 && v.pos.distanceToSquared(b.pos) < 400);
      const want = own && !$('card').hidden || gap < 14 ? 0 : seller ? 1.15 : 2.4;      // the visitor's boat waits while a card is open, and drifts through the market
      b.v += clamp(want - b.v, -1.6 * dt, .8 * dt); b.s = (b.s + b.v * dt) % moat.len;
      moat.pose(b.s, b.pos, dir, 4); b.pos.y += Math.sin(t * 1.1 + i) * .05; b.yaw = nose(dir);
      boats.set(i, b.pos, b.yaw, 1, Math.sin(t * .9 + i * 2) * .035, Math.sin(t * 1.3 + i) * .018);
    });
    [...riders.boat].sort((a, b) => a.pos.distanceToSquared(camera.position) - b.pos.distanceToSquared(camera.position)).slice(0, 5).forEach((b, i) => U.uBoat.value[i].set(b.pos.x, b.pos.z, -Math.cos(b.yaw), Math.sin(b.yaw)));
    boats.flush();
  });

  // monorail
  monorail();
  function monorail() {
  const rail = new Path(data.rail.map(p => V(...p))), wagon = [0, 1, 2].map(i => new Fleet(get('TrainCar' + i), 4));
  for (let i = 0; i < 4; i++) riders.train.push({ path: rail, s: 60 + i * rail.len / 4, pos: V(), yaw: 0, v: 13, sgn: i % 2 ? 1 : 1 });
  tick.push(dt => {
    riders.train.forEach((r, i) => {
      r.s += r.v * dt; if (r.s > rail.len + 45) r.s = -5;
      for (let c = 0; c < 3; c++) {
        rail.pose(r.s - c * 14.4, pos, dir, 5);
        { const u = r.s - c * 14.4; wagon[c].set(i, pos, nose(dir), u > 0 && u < rail.len ? 1 : 0); }      // off the line: out of sight
        if (!c) { r.pos.copy(pos); r.yaw = nose(dir); }
      }
    });
    wagon.forEach(f => f.flush());
  });
  }

  // aircraft
  const tour = curve([[-60, -70, 46], [50, -52, 50], [130, -30, 58], [214, 14, 74], [232, 118, 84], [205, 210, 92], [100, 226, 88], [0, 185, 78], [-45, 140, 66], [-104, 128, 60], [-108, 20, 48]].map(p => B(...p)), 400);
  const ring = curve(Array.from({ length: 12 }, (_, i) => B(60 + 420 * Math.cos(i * TAU / 12), 130 + 330 * Math.sin(i * TAU / 12), 120 + 22 * Math.sin(i * 1.7))), 400);
  const line = curve([[-300, -29, 52], [0, -29, 50], [300, -29, 55], [420, 60, 70], [300, 330, 95], [60, 330, 100], [-200, 300, 90], [-330, 120, 70]].map(p => B(...p)), 400);
  const NT = 18, taxis = new Fleet(get('AirTaxi'), NT), rotors = new Fleet(get('Rotor'), NT * 4, { noShadow: 1 });
  for (let i = 0; i < NT; i++) riders.taxi.push({ path: i < 11 ? tour : ring, s: rnd(0, 9) + i * (i < 11 ? tour.len / 11 : ring.len / 7), v: 10.5, o: i < 11 ? 0 : 34 + (i - 11) * 4, pos: V(), yaw: 0, roll: 0 });
  const NH = 34, hover = new Fleet(get('HoverCar'), NH, { noShadow: 1 }), hv = Array.from({ length: NH }, (_, i) => ({ path: i % 2 ? line : ring, s: rnd(0, 2000), v: rnd(20, 32), h: (i / 10 | 0) * 7 + (i % 2 ? -9 : 7), o: ((i >> 1) % 5 - 2) * 7, yaw: 0 }));      // each flies in a lane of its own
  const arm = V(), RM = new THREE.Matrix4(), RB = new THREE.Matrix4();
  const bank = (r, dt) => { const y = nose(dir), dy = Math.atan2(Math.sin(y - r.yaw), Math.cos(y - r.yaw)); r.yaw = y; r.roll = lerp(r.roll || 0, clamp(dy / Math.max(dt, .001) * .7, -.4, .4), Math.min(1, dt * 2)); };
  tick.push((dt, t) => {
    riders.taxi.forEach((r, i) => {
      r.s += r.v * dt;
      r.path.pose(r.s, r.pos, dir, 6); r.pos.y += r.o + Math.sin(t * .8 + i) * .5; bank(r, dt);
      taxis.set(i, r.pos, r.yaw, 1, r.roll, .05);
      RB.fromArray(taxis.m.array, i * 16);
      for (let k = 0; k < 4; k++) {
        arm.set(k & 1 ? 2.7 : -2.3, 1.12, k & 2 ? 3.1 : -3.1);
        RM.makeRotationY(t * 34 * (k === 0 || k === 3 ? 1 : -1) + i).setPosition(arm).premultiply(RB).toArray(rotors.m.array, (i * 4 + k) * 16);
      }
    });
    hv.forEach((r, i) => { r.s += r.v * dt; r.path.pose(r.s, pos, dir, 8); pos.y += r.h; pos.x += dir.z * r.o; pos.z -= dir.x * r.o; bank(r, dt); hover.set(i, pos, r.yaw, 1, r.roll); });
    taxis.flush(); rotors.flush(); hover.flush();
  });

  // sky lanterns rise, sway, and start again from the ground; the first few per colour are kept for the visitor
  const LN = ['amber', 'gold', 'pink', 'teal'], per = [130, 130, 80, 40], KEEP = 12;
  const fl = LN.map((k, i) => new Fleet(get('Lantern_' + k), per[i], { noShadow: 1, kind: 'lanterns' }));
  const fresh = l => { l.x = rnd(-170, 420); l.z = -rnd(-60, 460); l.y = rnd(2, 12); };
  const all = LN.flatMap((_, k) => Array.from({ length: per[k] }, (_, i) => { const l = { k, i, ph: rnd(0, 9), v: rnd(.5, 1.3), size: rnd(.9, 1.7), y: 0, mine: i < KEEP, on: i >= KEEP }; fresh(l); l.y = rnd(8, 190); return l; }));
  let nextMine = 0;
  const mine = all.filter(l => l.mine).sort((a, b) => a.i - b.i);
  releaseLantern = () => {
    if ($('lantern').disabled) return;
    if (!SHOW.lanterns) setShow('lanterns', true);
    const l = mine[nextMine++ % mine.length], c = camera.getWorldDirection(T1);
    Object.assign(l, { x: player.pos.x + c.x * 2.6, z: player.pos.z + c.z * 2.6, y: player.pos.y + .9, on: true, size: .55, v: 1.1, age: 0 });
  };
  tick.push((dt, t) => {
    for (const l of all) {
      l.age = (l.age ?? 9) + dt;
      l.y += l.v * dt * Math.min(1, .25 + l.age * .3);
      l.x += (Math.sin(t * .23 + l.ph) * .35 + .22) * dt;
      if (l.y > 200) l.mine ? l.on = false : fresh(l);
      const vis = !l.on ? 0 : Math.min(1, nightNow * 1.4) * (l.mine ? 1 : smoothstep(l.y, 2, 14) * (1 - smoothstep(l.y, 180, 200)));
      fl[l.k].set(l.i, pos.set(l.x + Math.sin(t * .5 + l.ph) * .8, l.y, l.z + Math.cos(t * .4 + l.ph) * .8), l.ph + t * .12, vis * l.size + 1e-4, Math.sin(t * .8 + l.ph) * .07, Math.cos(t * .7 + l.ph) * .07);
    }
    fl.forEach(f => f.flush());
  });
  finish();
}

// ---------- places, rides, talking ----------
const spots = [
  { at: [89, 1, 20.5], yaw: -.12, info: [92, 0, 6, 16] },
  { at: [56, 1, 36.8], yaw: -1.35, info: [40, 0, 37, 9] },
  { at: [-21.5, 1, -27], yaw: .02, info: [-22, 0, -60, 15] },
  { at: [18, 1, -94], yaw: 0, info: [18, 0, -106, 14] },
  { terrace: true, yaw: -.75 },
  { hall: 1 },
  { at: [32, 76, -338], yaw: -.76, pitch: -.03, swim: 1, info: [125, 0, -388, 12] },
  { at: [112, 67, -376], yaw: 2.84, pitch: -.13, swim: 1 },
  { at: [285, 11, 492], yaw: -2.44, pitch: -.12, swim: 1, info: [330, 0, 545, 40] },
  { at: [566, 30, 130], yaw: -.42, pitch: -.24, swim: 1 },
  { at: [-24.6, .3, 22], yaw: 0, market: 1 },
  { ring: 1 },
  { stair: 1, yaw: 0, pitch: .3 },
];      // names and texts: WORDS[..].spots, same order
const rides = ['boat', 'tuk', 'red', 'tram', 'train', 'taxi'], onRoad = k => k === 'tuk' || k === 'red' || k === 'tram';
const SEASPOTS = [
  { at: [52, 1.96, 21], yaw: -1.9, info: null },
  { at: [82, 5, 26], yaw: -.35, swim: 1, info: [92, 0, 6, 16] },
  { at: [-9, 5.5, 34], yaw: -1.25, swim: 1, info: [14, 0, 26.5, 12] },
  { at: [-29, 3, -5], yaw: 1.05, swim: 1, info: [-46, 0, -15, 14] },
  { at: [-22, 9, -26], yaw: 0, swim: 1, info: [-22, 0, -60, 16] },
  { at: [-66, 48, 70], yaw: -.75, swim: 1, pitch: -.2 },
  { at: [52, 72, -360], yaw: -.76, pitch: -.02, swim: 1, info: [125, 0, -388, 12] },
  { at: [106, 60, -312], yaw: 2.84, pitch: -.12, swim: 1 },
  { at: [58, 15, 86], yaw: 3.05, pitch: -.27, swim: 1, info: [62, 0, 122, 30] },
];
const SEAT = { sub: [-5.2, .5], boat: [-2.5, 1.75], tuk: [.75, 1.55], red: [1.45, 1.86], tram: [-1.2, 1.95], train: [-10.2, 2.3], taxi: [-3.4, .55] };
let back = null, action = null;

const show = (el, on) => { if (el.hidden === on) el.hidden = !on; };
function sheet(h, t, goods) { $('card').querySelector('h2').textContent = h; $('card').querySelector('p').textContent = t; $('goods').replaceChildren(...(goods || [])); show($('goods'), !!goods); show($('card'), true); }
function card(s) { const [, h, t] = W.spots[spots.indexOf(s)]; sheet(h, t); }

// ---------- shopping, praying ----------
const purse = { money: 1000, bag: {} };      // bag: 'stall,item' -> how many
const bagText = () => Object.entries(purse.bag).filter(([, n]) => n > 0).map(([k, n]) => { const [s, i] = k.split(','); return W.stalls[s][+i][0] + (n > 1 ? ' ×' + n : ''); }).join(', ') || W.empty;
function shop(v) {
  const [name, ...items] = W.stalls[v.goods];
  sheet(name, W.wallet(purse.money) + ' · ' + W.bag(bagText()) + (v.goods < 4 ? '' : W.trade), items.map(([label, price], i) => {
    const li = document.createElement('li'), s = document.createElement('span'), b = document.createElement('button');
    s.textContent = label; b.textContent = price > purse.money ? W.poor : W.baht(price); b.disabled = price > purse.money; b.setAttribute('aria-label', label + ' ' + b.textContent);
    b.onclick = () => { if (!buy(v, i + 1)) return; shop(v); $('goods').querySelectorAll('button')[i]?.focus(); };
    li.append(s, b); return li;
  }).concat(v.goods < 4 ? [] : Object.keys(purse.bag).filter(k => purse.bag[k] > 0).map(k => {      // boat sellers also buy from the visitor
    const li = document.createElement('li'), s = document.createElement('span'), b = document.createElement('button'), [a, i] = k.split(','), label = W.sell + W.stalls[a][+i][0] + ' ×' + purse.bag[k];
    s.textContent = label; b.textContent = W.earn(worth(k)); b.setAttribute('aria-label', label + ' ' + b.textContent);
    b.onclick = () => { const at = [...$('goods').querySelectorAll('button')].indexOf(b); if (!sell(k)) return; shop(v); const all = $('goods').querySelectorAll('button'); all[Math.min(at, all.length - 1)].focus(); };
    li.append(s, b); return li;
  })));
}
/** What a boat seller pays: more than the price for goods from the street market, less for goods from the boats. */
const worth = k => { const [a, i] = k.split(','); return Math.round(W.stalls[a][+i][1] * (+a < 4 ? 1.2 : .8)); };
function sell(k) {
  if (!(purse.bag[k] > 0)) return false;
  purse.bag[k]--; purse.money += worth(k); coin(); return true;
}
function buy(v, i) {
  const price = W.stalls[v.goods][i][1], k = v.goods + ',' + i;
  if (price > purse.money) return false;
  purse.money -= price; purse.bag[k] = (purse.bag[k] || 0) + 1; coin();
  v.waiTo = U.uTime.value + 1.8; speak(v, W.thanks[v.goods === 3 || v.goods === 4 ? 2 : Math.floor(rnd(0, 2))], 3);
  return true;
}
const halls = [];
// ---------- led walks: around the hall, and up the serpent stair ----------
let ringPath = null, stair = null, climbing = false;
/** Lead the visitor along a path; looking around stays free, and any step of their own ends it. */
function lead(path, v, text, done) {
  setFly(false); show($('card'), false); keys.clear(); bell();
  player.trail = { path, v, text, done, s: 0, t: 0, from: player.pos.clone(), yaw: player.yaw };
}
const TP = V(), TD = V();
function trailing(dt) {
  const q = player.trail, p = player.pos; q.t += dt; q.s += q.v * dt * smoothstep(q.t, .8, 2.6);
  q.path.pose(q.s, TP, TD, 1.2); const u = smoothstep(q.t, 0, 2);
  p.x = lerp(q.from.x, TP.x, u); p.z = lerp(q.from.z, TP.z, u); p.y = lerp(p.y, floorAt(p.x, p.y, p.z), Math.min(1, dt * 9)); player.vy = 0; player.ground = true;
  const goal = Math.atan2(-TD.x, -TD.z), turn = Math.atan2(Math.sin(goal - q.yaw), Math.cos(goal - q.yaw)) * Math.min(1, dt * 2.2); q.yaw += turn; player.yaw += turn;
  if (q.s >= q.path.len) { player.trail = null; q.done?.(); }
}
const meditate = () => lead(ringPath, .95, q => W.paces[Math.floor(q.s / .62) % 2] + ' · ' + W.lap(Math.floor(q.s / q.path.len * 100)), () => { bell(); sheet(...W.rounded); });
const climb = () => lead(stair.path, 1.45);
/** The step the visitor stands on, or -1 away from the stair. */
function stepNow() {
  const [, a, b] = stair.path.p, p = player.pos, u = (p.z - a.z) / (b.z - a.z);
  return Math.abs(p.x - a.x) > stair.half + .3 || u < 0 || u > 1 || Math.abs(p.y - lerp(a.y, b.y, u)) > 2.5 ? -1 : Math.ceil(u * stair.steps);
}
function pray(h) { player.pray = { h, t: 0, from: player.pos.clone(), yaw: player.yaw, pitch: player.pitch, rung: 0 }; show($('card'), false); keys.clear(); bell(); }
/** Kneel, bow three times, then a wish. Returns false once the visitor is up again. */
function praying(dt) {
  const q = player.pray, still = matchMedia('(prefers-reduced-motion:reduce)').matches; q.t += dt;
  const u = smoothstep(q.t, 0, 1.4), b = still ? 0 : clamp((q.t - 1.9) / 1.9, 0, 3), down = b < 3 ? Math.sin((b % 1) * Math.PI) ** 2 : 0, turn = Math.atan2(Math.sin(q.h.rot - q.yaw), Math.cos(q.h.rot - q.yaw));
  player.pos.lerpVectors(q.from, q.h.pos, u); player.yaw = q.yaw + turn * u; player.pitch = lerp(q.pitch, .20, u) - down * 1.15;
  camera.position.set(player.pos.x - Math.sin(player.yaw) * down * .4, player.pos.y + lerp(1.64, .98, u) - down * .5, player.pos.z - Math.cos(player.yaw) * down * .4);
  camera.rotation.set(player.pitch, player.yaw, 0);
  if (q.t > 8 && !q.done) {
    q.done = true; bell();
    const g = ['0,4', '2,4', '6,2'].find(k => purse.bag[k] > 0); if (g) purse.bag[g]--;
    sheet(W.bless, (g ? W.offered : '') + W.blessings[Math.floor(rnd(0, W.blessings.length))]);
  }
  if (q.done && (keys.size || stick.x || stick.y || hand.f || $('card').hidden)) { player.pray = null; show($('card'), false); }
}
/** Which hall is nearest, and what can be heard here. Runs a few times a second. */
function surroundings(t) {
  const c = camera.position, d = o => o.pos.distanceTo(c), g = halls.reduce((a, b) => a.mid.distanceTo(c) < b.mid.distanceTo(c) ? a : b);
  U.uHall.value.set(g.mid.x, g.mid.z, Math.cos(g.rot), Math.sin(g.rot)); U.uHallS.value.set(g.hw, g.hl, g.pos.y, g.pos.y + g.h - .1);
  if (!sound.ctx) return;
  const top = (l, n) => [...l].sort((a, b) => d(a) - d(b)).slice(0, n), dx = Math.max(-114 - c.x, c.x - 239), dz = Math.max(-244 - c.z, c.z - 14), edge = dx > 0 || dz > 0 ? Math.hypot(Math.max(dx, 0), Math.max(dz, 0)) : Math.min(-dx, -dz);
  const own = player.ride, crowd = SHOW.people ? walkers.reduce((s, w) => s + (d(w) < 26 ? 1 - d(w) / 26 : 0), 0) / 7 + vendors.reduce((s, w) => s + (d(w) < 20 ? 1 - d(w) / 20 : 0), 0) / 7 : 0;
  camera.getWorldDirection(T2);
  mix({ sea: SEA, inside: SEA && !player.fly && !own, ear: { x: c.x, y: c.y, z: c.z, fx: T2.x, fz: T2.z }, day: 1 - nightNow, green: c.x > -100 && c.x < 225 && c.z < 0 && c.z > -230 ? 1 : .45, water: Math.max(own?.kind === 'boat' ? 1 : 0, Math.exp(-edge / 9) * Math.exp(-Math.max(0, c.y - 3) / 12)),
    fall: falls.reduce((m, f) => Math.max(m, Math.exp(-Math.hypot(f.x - c.x, f.z - c.z) / 22)), 0), crowd: Math.min(1, crowd), high: smoothstep(c.y, 6, 60),
    cars: SHOW.cars ? top(near.cars, 3) : [], drones: top(SEA ? riders.sub : riders.taxi, 2) }, t);
}
const nearVendor = () => vendors.find(v => v.pos.distanceTo(player.pos) < 4.3);
function goTo(s) {
  leave(); setFly(!!s.swim); player.pray = player.trail = null; climbing = false;
  player.pos.copy(s.pos); player.yaw = s.yaw; player.pitch = s.pitch ?? .04; player.vy = 0;
  if (s.market) {      // the ring of boats turns until one lies where the market begins
    const l = riders.boat, by = 3 - l[0].s; for (const b of l) { b.s = (b.s + by + b.path.len) % b.path.len; b.path.at(b.s, b.pos); }
    board('boat'); player.yaw = .45;
  }
  mark();
}
/** Show in the row of places where the visitor is, or what they ride. */
let here = -1;
function mark() {
  let at = -1, near = 40;
  if (player.ride) at = spots.length + rides.indexOf(player.ride.kind);
  else spots.forEach((s, i) => { const d = s.pos?.distanceTo(player.pos);      // no places yet while loading
    if (d < near) { near = d; at = i; } });
  if (at === here) return;
  here = at; const row = $('places');
  [...row.children].forEach((b, i) => { if (i !== at) return b.removeAttribute('aria-current'); b.setAttribute('aria-current', 'true'); row.scrollTo({ left: b.offsetLeft - row.clientWidth / 2 + b.offsetWidth / 2 }); });
}
function board(kind) {
  player.pray = player.trail = null;
  const list = riders[kind].filter(r => onRoad(kind) ? r.pos.x > -112 && r.pos.x < 226 : kind !== 'train' || r.s < r.path.len * .55 && r.s > 40);
  const r = (list.length ? list : riders[kind]).reduce((a, b) => a.pos.distanceToSquared(player.pos) < b.pos.distanceToSquared(player.pos) ? a : b);
  if (!player.ride) back = player.pos.clone();
  setFly(false);
  if (onRoad(kind) && !SHOW.cars) setShow('cars', true);
  player.ride = { r, kind }; player.yaw = 0; player.pitch = 0;
  show($('exit'), true); show($('card'), false);
  $('exit').lastElementChild.textContent = W.leave(W[kind]); mark();
}
function leave() {
  if (!player.ride) return;
  const { r, kind } = player.ride;
  player.ride = null; show($('exit'), false);
  player.yaw = camera.rotation.y; player.vy = 0;
  if (onRoad(kind)) {                       // step out onto the pavement; other rides return to where you boarded
    const p = V(r.pos.x, 1, 36.8);
    if (Math.abs(r.pos.z - 29) < 5 && r.pos.x > -88 && r.pos.x < 325) return void player.pos.copy(p);
  }
  player.pos.copy(back);
}
function setFly(on) { player.fly = on; if (on) player.pray = player.trail = null; $('fly').setAttribute('aria-pressed', on); }
let talk = null;
function greet(x, y) {
  if (!SHOW.people) return;
  const ray = new THREE.Raycaster();
  ray.setFromCamera(new THREE.Vector2(x / innerWidth * 2 - 1, 1 - y / innerHeight * 2), camera);
  let best = null, bd = 25;
  for (const w of walkers) {
    if (w.calm) continue;      // not while they meditate
    const c = T1.copy(w.pos); c.y += 1;
    const d = c.distanceTo(camera.position);
    if (d < bd && ray.ray.distanceToPoint(c) < .75 && ray.ray.direction.dot(T2.subVectors(c, camera.position)) > 0) { best = w; bd = d; }
  }
  if (best) hail(best);
}
function speak(w, text, secs, next) { talk = { w, until: U.uTime.value + secs, next }; $('say').textContent = text; }
/** Greet: they stop, turn, wai and answer; a monk only bows the head. */
function hail(w) {
  const t = U.uTime.value; w.stop = t + 6.5; w.met = t + 14;
  w.waiTo = t + 2;
  speak(w, W[FEMALE.has(w.v) ? 'her' : 'him'], 2.3, W.hello[Math.floor(rnd(0, nightNow < .5 ? 4 : 5))]);      // the last line is about lanterns at night
}

// ---------- input ----------
const keys = new Set(), stick = { x: 0, y: 0 };
/** Menus fade out when nobody touches them; the Menu button stays faintly visible. */
let idle = 0;
function wake() {
  $('hud').classList.remove('idle'); clearTimeout(idle);
  idle = setTimeout(() => { if ($('o-hide').checked && $('opts').hidden && $('time').hidden && $('start').hidden) $('hud').classList.add('idle'); }, 4000);
}
function openMenu(on, id = 'opts') { for (const [b, panel] of [['menu', 'opts'], ['when', 'time']]) { const open = on && panel === id; show($(panel), open); $(b).setAttribute('aria-expanded', open); } wake(); }
/** Escape closes what is open, innermost first, and hands the keyboard back. */
function escape() {
  if (!$('start').hidden) { if (!$('how').hidden && !$('hud').hidden && loading.done) $('go').click(); return; }
  const from = !$('opts').hidden ? 'menu' : !$('time').hidden ? 'when' : '';
  if (from) { openMenu(false); $(from).focus(); } else if (!$('card').hidden) { show($('card'), false); $('view').focus(); }
}
function zoom(k) { camera.fov = clamp(camera.fov * k, 22, 68); camera.updateProjectionMatrix(); }

// ---------- hand gestures: the camera picture is read in the page and goes nowhere else ----------
const MP = 'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.21', MODEL = 'https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task';
const hand = { f: 0, yaw: 0, pitch: 0, zoom: 0, x: 0, y: 0, over: null, name: '', held: 0, done: false, on: false, stream: null, reader: null };
const canHand = () => !!navigator.mediaDevices?.getUserMedia && self === top;      // framed pages, such as a claude.ai artifact, get no camera
/** Thumb and first finger spread like an L, or pinched: the reader has no names for these two, so they are measured. l: 21 points, k: picture width / height. */
function pose(l, k = 4 / 3) {
  const d = (a, b) => Math.hypot((l[a].x - l[b].x) * k, l[a].y - l[b].y), size = d(0, 9) || 1, out = f => d(0, f + 3) > d(0, f + 1) * 1.12, gap = d(4, 8) / size;
  if (gap < .28 && out(9) && out(13)) return 'Zoom_Out';
  if (gap > .85 && out(5) && !out(9) && !out(13) && !out(17) && d(4, 5) > size * .55) return 'Zoom_In';
  return '';
}
/** The pointer that follows an open hand, and the button under it. */
function cursorAt(x, y) {
  hand.x = clamp(x * 1.35, -1, 1); hand.y = clamp(y * 1.35, -1, 1);
  const px = (hand.x + 1) / 2 * innerWidth, py = (hand.y + 1) / 2 * innerHeight, c = $('aim');
  c.style.transform = `translate(${px}px,${py}px)`;
  const over = document.elementFromPoint(clamp(px, 1, innerWidth - 2), clamp(py, 1, innerHeight - 2))?.closest('button:not(:disabled),label') || null;
  if (over !== hand.over) { hand.over?.classList.remove('aimed'); over?.classList.add('aimed'); hand.over = over; }
  c.classList.toggle('on', !!over);
  return [px, py];
}
/** One reading: gesture name, hand position -1..1 (right and down positive, as the visitor sees it), seconds since the last. */
function readHand(name, x, y, dt) {
  if (!W.signs[name]) name = '';
  if (name !== hand.name) { hand.name = name; hand.held = 0; hand.done = false; }
  hand.held += dt;
  const slack = (v, s) => Math.sign(v) * Math.max(0, Math.abs(v) - s), walk = name === 'Pointing_Up' ? 1 : name === 'Thumb_Down' ? -1 : 0, palm = name === 'Open_Palm';
  if (name) wake();
  if (palm) cursorAt(x, y);
  const still = !palm || hand.over;      // over a button the view holds still, so it can be selected
  hand.f = hand.held > .15 ? walk : 0;
  hand.yaw = walk ? -slack(x, .18) * 1.9 : still ? 0 : -slack(hand.x, .42) * 2.4;
  hand.pitch = still ? 0 : -slack(hand.y, .42) * 1.4;
  hand.zoom = hand.held > .2 ? +(name === 'Zoom_Out') - +(name === 'Zoom_In') : 0;
  if (hand.held > (name === 'Closed_Fist' ? .2 : .45) && !hand.done) {      // one action per showing, so a held sign does not repeat
    hand.done = true;
    if (name === 'Closed_Fist') pick();
    if (name === 'Thumb_Up') interact();
    if (name === 'Victory') releaseLantern();
    if (name === 'ILoveYou' && !player.ride) setFly(!player.fly);
  }
  $('sign').textContent = name ? W.signs[name][1] : W.handNone;
}
/** Closing the hand presses the button under the pointer, or greets the person there. */
function pick() {
  if (hand.over?.isConnected) return hand.over.click();
  greet((hand.x + 1) / 2 * innerWidth, (hand.y + 1) / 2 * innerHeight);
}
async function startHand(on) {
  hand.on = on; show($('signs'), on); show($('hand'), on); show($('aim'), on); $('o-hand').checked = on; if (on) cursorAt(0, 0);
  if (!on) { hand.stream?.getTracks().forEach(t => t.stop()); hand.stream = null; hand.f = hand.yaw = hand.pitch = hand.zoom = 0; hand.name = ''; hand.over?.classList.remove('aimed'); hand.over = null; return; }
  $('sign').textContent = W.handLoad;
  const fail = why => { if (hand.on) { startHand(false); show($('hand'), true); $('sign').textContent = W[why]; setTimeout(() => hand.on || show($('hand'), false), 6000); } };
  let s;
  try { s = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: 320, height: 240 } }); } catch { return fail('handOff'); }
  if (!hand.on) return s.getTracks().forEach(t => t.stop());
  hand.stream = s;
  try { $('cam').srcObject = s; await $('cam').play(); hand.reader ??= await loadHand(); } catch (e) { console.warn(e); return fail('handNet'); }
  let was = performance.now(), seen = was;
  const loop = () => {
    if (hand.stream !== s) return;
    const now = performance.now(), v = $('cam');
    if (v.readyState >= 2 && document.visibilityState === 'visible') {
      const r = hand.reader.recognizeForVideo(v, now), g = r.gestures[0]?.[0], p = r.landmarks[0]?.[9];
      if (p) { seen = now; readHand(pose(r.landmarks[0], v.videoWidth / v.videoHeight) || (g && g.score > .5 ? g.categoryName : ''), 1 - 2 * p.x, 2 * p.y - 1, (now - was) / 1000); }
      else if (now - seen > 250) readHand('', 0, 0, 0);
    }
    was = now; setTimeout(loop, touch ? 100 : 70);
  };
  loop();
}
async function loadHand() {
  const { FilesetResolver, GestureRecognizer } = await import(MP + '/vision_bundle.mjs');
  const files = await FilesetResolver.forVisionTasks(MP + '/wasm'), make = delegate => GestureRecognizer.createFromOptions(files, { baseOptions: { modelAssetPath: MODEL, delegate }, runningMode: 'VIDEO', numHands: 1 });
  return make('GPU').catch(() => make('CPU'));      // some phones cannot run it on the graphics chip
}
function interact() {
  if (player.ride && !$('card').hidden) return show($('card'), false);      // the first press ends the shopping, not the ride
  if (action) action(); else if (player.ride) leave();
}
function bindUI() {
  addEventListener('keydown', e => {
    if (e.code === 'Escape') return escape();
    if (!$('start').hidden || e.target.matches('input,select') || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.code === 'Space' && e.target.matches('button')) return;
    keys.add(e.code);
    if (/^(Space|Arrow)/.test(e.code)) e.preventDefault();
    if (e.repeat) return;
    if (e.code === 'KeyE') interact();
    if (e.code === 'KeyF' && !player.ride) setFly(!player.fly);
    if (e.code === 'KeyL') releaseLantern();
  });
  addEventListener('keyup', e => keys.delete(e.code));
  addEventListener('blur', () => keys.clear());
  $('menu').onclick = () => openMenu($('opts').hidden); $('when').onclick = () => openMenu($('time').hidden, 'time');
  $('o-hide').onchange = wake; $('o-sound').onchange = e => { startSound(); setSound(e.target.checked); };
  for (const k in SHOW) $('o-' + k).onchange = e => setShow(k, e.target.checked);
  $('o-hand').disabled = !canHand(); show($('handwhere'), !canHand()); $('o-hand').onchange = e => startHand(e.target.checked);
  $('o-mist').onchange = e => { keep('mist', e.target.value); setMist(+e.target.value); };
  $('o-detail').onchange = e => { keep('detail', e.target.value); setDetail(+e.target.value); };
  $('o-picture').onchange = e => { keep('picture', e.target.value); setPicture(+e.target.value); };
  $('hud').addEventListener('pointerdown', wake); $('hud').addEventListener('focusin', wake);
  addEventListener('pointermove', e => e.pointerType === 'mouse' && !e.buttons && (e.movementX || e.movementY) && wake());
  const c = $('view'), two = new Map(); let drag = null, span = 0;
  c.addEventListener('wheel', e => { e.preventDefault(); zoom(Math.exp(clamp(e.deltaY, -120, 120) * .0012)); }, { passive: false });
  c.addEventListener('pointerdown', e => { two.set(e.pointerId, e); span = 0; drag = { id: e.pointerId, x: e.clientX, y: e.clientY, moved: 0 }; c.setPointerCapture(e.pointerId); document.activeElement?.blur(); });
  c.addEventListener('pointermove', e => {
    if (two.has(e.pointerId)) two.set(e.pointerId, e);
    if (two.size === 2) {      // pinch
      const [a, b] = two.values(), d = Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
      if (span) zoom(span / d);
      span = d; if (drag) { drag.x = e.clientX; drag.y = e.clientY; drag.moved = 99; drag.id = e.pointerId; }
      return;
    }
    if (drag?.id !== e.pointerId) return;
    const k = e.pointerType === 'touch' ? .0055 : .0036, dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    player.yaw += dx * k; player.pitch = clamp(player.pitch + dy * k, -1.45, 1.45);
    drag.x = e.clientX; drag.y = e.clientY; drag.moved += Math.abs(dx) + Math.abs(dy);
  });
  c.addEventListener('pointerup', e => { two.delete(e.pointerId); if (drag?.moved < 6) { greet(e.clientX, e.clientY); openMenu(false); } drag = null; });
  c.addEventListener('pointercancel', e => { two.delete(e.pointerId); drag = null; });
  const st = $('stick');
  const mv = e => {
    const r = st.getBoundingClientRect(); let x = (e.clientX - r.x) / r.width * 2 - 1, y = (e.clientY - r.y) / r.height * 2 - 1; const l = Math.max(1, Math.hypot(x, y));
    stick.x = x / l; stick.y = y / l; st.firstElementChild.style.transform = `translate(${stick.x * 36}px,${stick.y * 36}px)`;
  };
  st.addEventListener('pointerdown', e => { st.setPointerCapture(e.pointerId); mv(e); });
  st.addEventListener('pointermove', e => st.hasPointerCapture(e.pointerId) && mv(e));
  st.addEventListener('lostpointercapture', () => { stick.x = stick.y = 0; st.firstElementChild.style.transform = ''; });
  $('lantern').onclick = () => releaseLantern();
  $('fly').onclick = () => player.ride || setFly(!player.fly);
  $('exit').onclick = leave; $('prompt').onclick = interact;
  $('close').onclick = () => { show($('card'), false); $('view').focus(); };
  $('full').onclick = () => { const d = document, r = d.documentElement; Promise.resolve(d.fullscreenElement || d.webkitFullscreenElement ? (d.exitFullscreen || d.webkitExitFullscreen).call(d) : (r.requestFullscreen || r.webkitRequestFullscreen).call(r)).catch(() => {}); };
  $('clock').oninput = e => { autoTime = false; $('auto').setAttribute('aria-pressed', false); setTime(+e.target.value); };
  document.querySelectorAll('[data-t]').forEach(b => b.onclick = () => { timeGoal = +b.dataset.t; });
  $('auto').onclick = () => { autoTime = !autoTime; $('auto').setAttribute('aria-pressed', autoTime); };
}
let timeGoal = null;

// ---------- walking ----------
const ray = new THREE.Ray(), DOWN = V(0, -1, 0);
function hit(ox, oy, oz, d, far) { ray.origin.set(ox, oy, oz); ray.direction.copy(d); return bvh.raycastFirst(ray, THREE.DoubleSide, 0, far); }
function floorAt(x, y, z) { const h = hit(x, y + .75, z, DOWN, 80); return h ? h.point.y : 0; }
const step = V();
function tryMove(dx, dz) {
  const p = player.pos, l = Math.hypot(dx, dz);
  if (!l) return;
  step.set(dx / l, 0, dz / l);
  for (const h of [.6, 1.1, 1.6]) for (const s of [-.22, .22])
    if (hit(p.x - step.z * s, p.y + h, p.z + step.x * s, step, l + .32)) return;
  const f = floorAt(p.x + dx, p.y, p.z + dz);
  if (f < p.y - 1.1 && player.ground) return;        // no walking off the moat bank or the terrace
  p.x += dx; p.z += dz;
}
let bob = 0;
function move(dt) {
  const k = (...a) => +a.some(c => keys.has(c));
  if (hand.zoom) zoom(Math.exp(hand.zoom * dt * .9));
  player.yaw += hand.yaw * dt; player.pitch = clamp(player.pitch + hand.pitch * dt, -1.45, 1.45);
  let f = k('KeyW', 'ArrowUp') - k('KeyS', 'ArrowDown') - stick.y + hand.f, r = k('KeyD', 'ArrowRight') - k('KeyA', 'ArrowLeft') + stick.x;
  const l = Math.max(1, Math.hypot(f, r)), run = k('ShiftLeft', 'ShiftRight') || Math.hypot(stick.x, stick.y) > .96;
  f /= l; r /= l;
  const p = player.pos, sy = Math.sin(player.yaw), cy = Math.cos(player.yaw);
  if (player.pray) return praying(dt);
  if (player.trail) { if (f || r) player.trail = null; else trailing(dt); }
  else if (player.ride) {
    const { r: v, kind } = player.ride, [sx, h] = SEAT[kind], c = Math.cos(v.yaw), s = Math.sin(v.yaw);
    p.set(v.pos.x + sx * c, v.pos.y, v.pos.z - sx * s);
    camera.position.set(p.x, v.pos.y + h, p.z);
    camera.rotation.set(player.pitch, v.yaw + Math.PI / 2 + player.yaw, kind === 'taxi' ? -(v.roll || 0) * .5 : 0);
    return;
  }
  if (player.fly) {
    const sp = (SEA ? run ? 16 : 5.5 : run ? 70 : 24) * dt, up = k('Space') - k('KeyC'), cp = Math.cos(player.pitch);
    p.x = clamp(p.x + (-sy * f * cp + cy * r) * sp, -900, 1000); p.z = clamp(p.z + (-cy * f * cp - sy * r) * sp, -900, 800);
    p.y = clamp(p.y + (Math.sin(player.pitch) * f + up) * sp, floorAt(p.x, p.y, p.z), SEA ? 95 : 420);
  } else {
    const sp = (run ? 6.5 : 2.6) * dt, dx = (-sy * f + cy * r) * sp, dz = (-cy * f - sy * r) * sp;
    tryMove(dx, 0); tryMove(0, dz);
    if (p.y < -4) { p.y = 6; player.vy = 0; }      // never lose the visitor under the map
    const g = floorAt(p.x, p.y, p.z);
    if (player.ground && k('Space')) { player.vy = 4.6; player.ground = false; }
    player.vy -= 12 * dt;
    p.y += player.vy * dt;
    if (p.y <= g || player.ground && p.y - g < .65) { p.y = player.ground ? lerp(p.y, g, Math.min(1, dt * 14)) : g; player.vy = 0; player.ground = true; } else player.ground = false;
    if (f || r) bob += dt * (run ? 13 : 8.5);
  }
  const amp = matchMedia('(prefers-reduced-motion:reduce)').matches || player.fly ? 0 : .022;
  const drift = SEA && player.fly && !matchMedia('(prefers-reduced-motion:reduce)').matches ? Math.sin(U.uTime.value * .9) * .07 : 0;
  camera.position.set(p.x, p.y + 1.64 + Math.sin(bob) * amp + drift, p.z);
  camera.rotation.set(player.pitch, player.yaw, 0);
}
function prompts(t) {
  action = null;
  let text = '';
  const n = stair && !player.ride && !player.fly ? stepNow() : -1;
  if (n >= 0 && n < 40) climbing = true;
  else if (n < 0 && climbing) { if (player.pos.z < stair.path.p[2].z - 1.5 && player.pos.y > stair.path.p[2].y - 2) { climbing = false; bell(); sheet(...W.summit); } else if (player.pos.y < 3) climbing = false; }
  const line = onRoad(player.ride?.kind) ? W.tour.find(q => Math.abs(q[0] - player.pos.x) < 17)?.[1] : n >= 0 ? W.stair(n > stair.steps - 5 ? stair.steps : Math.floor(n / 5) * 5, stair.steps) + (player.trail ? W.ownWay : '') : player.trail?.text ? player.trail.text(player.trail) + W.ownWay : '';
  $('guide').setAttribute('aria-live', player.trail ? 'off' : 'polite');      // a screen reader need not say every step
  if (line && $('guide').textContent !== line) $('guide').textContent = line;
  show($('guide'), !!line);
  if (!player.ride && (!player.fly || SEA) && !player.pray && !player.trail) {
    const h = halls.find(h => h.pos.distanceTo(player.pos) < 5), v = SHOW.people && nearVendor();
    const p = SHOW.people && walkers.find(w => !(w.met > t) && Math.abs(w.pos.y - player.pos.y) < 1.5 && Math.hypot(w.pos.x - player.pos.x, w.pos.z - player.pos.z) < 2.3 && (w.pos.x - player.pos.x) * -Math.sin(player.yaw) + (w.pos.z - player.pos.z) * -Math.cos(player.yaw) > .6);
    if (h) { text = W.pray; action = () => pray(h); }
    else if (v) { text = W.shop; action = () => shop(v); }
    else if (ringPath && ringPath.p[0].distanceTo(player.pos) < 4.5) { text = W.round; action = meditate; }
    else if (stair && Math.abs(player.pos.x - stair.path.p[1].x) < 7 && Math.abs(player.pos.z - stair.path.p[0].z) < 11 && player.pos.y < 3) { text = W.climb; action = climb; }
    else if (p) { text = W.greet; action = () => hail(p); }
    else for (const k of rides) {
      if (k === 'train' || k === 'taxi' || onRoad(k) && !SHOW.cars) continue;
      if (riders[k].some(r => r.pos.distanceTo(player.pos) < (k === 'boat' || k === 'sub' ? 9 : 4.5))) { text = W.ride(W[k]); action = () => board(k); }
    }
    if (!action) for (const s of spots) if (s.info && Math.hypot(player.pos.x - s.info[0], player.pos.z - s.info[2]) < s.info[3]) { text = W.read(W.spots[spots.indexOf(s)][1]); action = () => card(s); }
  }
  if (player.ride?.kind === 'boat' && SHOW.people) {
    const v = vendors.filter(v => v.goods > 3).reduce((a, b) => a.pos.distanceTo(player.pos) < b.pos.distanceTo(player.pos) ? a : b);
    if (v.pos.distanceTo(player.pos) < 5.6) { text = W.shop + ': ' + W.stalls[v.goods][0]; action = () => shop(v); }
  }
  if (text && $('prompt').dataset.x !== text) $('prompt').textContent = (touch ? '' : 'E  ') + text;
  $('prompt').dataset.x = text;
  show($('prompt'), !!text && $('card').hidden);
  if (talk) {
    const v = T1.copy(talk.w.pos); v.y += 2; v.project(camera);
    const on = t < talk.until && v.z < 1;
    show($('say'), on);
    if (on) { $('say').style.left = (v.x * .5 + .5) * innerWidth + 'px'; $('say').style.top = (.5 - v.y * .5) * innerHeight + 'px'; } else if (t >= talk.until) talk.next ? speak(talk.w, talk.next, 4) : talk = null;
  }
}

// ---------- planar reflection of the street and moat ----------
const plane = new THREE.Plane(), clip = new THREE.Vector4(), q4 = new THREE.Vector4();
function renderMirror() {
  const h = player.ride?.kind === 'boat' ? -1.3 : 0, v = mirror.cam;      // shortcut: one mirror plane, so the moat is slightly off when seen from the street
  v.copy(camera, false); v.layers.set(0);
  v.position.set(camera.position.x, 2 * h - camera.position.y, camera.position.z);
  v.rotation.set(-camera.rotation.x, camera.rotation.y, -camera.rotation.z, 'YXZ');
  v.updateMatrixWorld(true);
  v.projectionMatrix.copy(camera.projectionMatrix);
  U.uMirrorVP.value.multiplyMatrices(v.projectionMatrix, v.matrixWorldInverse);
  // oblique near plane: only draw what stands above the ground
  plane.set(V(0, 1, 0), -h - .06).applyMatrix4(v.matrixWorldInverse);
  clip.set(plane.normal.x, plane.normal.y, plane.normal.z, plane.constant);
  const e = v.projectionMatrix.elements;
  q4.set((Math.sign(clip.x) + e[8]) / e[0], (Math.sign(clip.y) + e[9]) / e[5], -1, (1 + e[10]) / e[14]);
  clip.multiplyScalar(2 / clip.dot(q4));
  e[2] = clip.x; e[6] = clip.y; e[10] = clip.z + 1; e[14] = clip.w;
  v.projectionMatrixInverse.copy(v.projectionMatrix).invert();
  U.uMirrorOn.value = 0; U.uMirror.value = null;       // a target cannot be read while it is drawn
  renderer.setRenderTarget(mirror.rt);
  renderer.clear();
  renderer.render(scene, v);
  renderer.setRenderTarget(null);
  U.uMirror.value = mirror.rt.texture; U.uMirrorOn.value = 1;
}

// ---------- frame loop and automatic quality ----------
let quality = touch ? 1 : 2, frames = 0, spent = 0, last = 0, fps = 0, trial = 0, rising = 0, settled = false;
function resize() {
  const w = innerWidth, h = innerHeight, pr = Math.min(devicePixelRatio, [.75, 1, 1.5, 2][quality]);
  renderer.setPixelRatio(pr); renderer.setSize(w, h, false);
  composer.setPixelRatio(pr); composer.setSize(w, h);
  mirror.rt.setSize(Math.ceil(w * pr / 2), Math.ceil(h * pr / 2));
  camera.aspect = w / h; camera.updateProjectionMatrix(); U.px.value = h * pr;
}
function setQuality(q) {
  quality = q; U.uGrow.value = detail ? [0, 16, 26, 30][q] : 0; bloom.enabled = q > 0; ao.enabled = q > 0; ao.look.reach.value = SEA ? 30 : 260; ao.join.uniforms.cap.value = SEA ? 3 : 40; U.uSoft.value = +(q > 1); mirror.on = q > 0 && !SEA; U.uMirrorOn.value = +mirror.on;
  const px = Math.min(q === 3 ? 4096 : q ? 2048 : 1024, renderer.capabilities.maxTextureSize);
  for (const { shadow } of [sunNear, sun]) if (shadow.mapSize.x !== px) { shadow.mapSize.set(px, px); shadow.map?.dispose(); shadow.map = null; }
  resun = true; resize();
}
// what the visitor chose in the menu; picture 0 = automatic, 1..4 = fixed
const keep = (k, v) => { try { if (v !== undefined) localStorage.setItem(k, v); return localStorage.getItem(k); } catch { return null; } };
let detail = clamp(parseInt(keep('detail')) >= 0 ? +keep('detail') : touch ? 1 : 2, 0, 2), picture = clamp(parseInt(keep('picture')) || 0, 0, 4);
function setPicture(p) { picture = p; $('o-picture').value = p; settled = p > 0; trial = rising = 0; setQuality(p ? p - 1 : touch ? 1 : 2); }
function setMist(l) { mistLevel = MISTS[l] ? l : 2; $('o-mist').value = mistLevel; setTime(clock); }
function setDetail(d) { detail = d; $('o-detail').value = d; setQuality(quality); }
let n = 0;
function frame(now) {
  const real = clamp((now - last) / 1000, 0, 1), dt = Math.min(.05, real);
  last = now;
  const t = U.uTime.value += dt; MIST.uMist.value.y = t;
  if (timeGoal !== null) {
    const d = ((timeGoal - clock + 36) % 24) - 12;
    if (Math.abs(d) < .06) { setTime(timeGoal); timeGoal = null; } else setTime(clock + clamp(d * dt * 2.2, -.35, .35));
  } else if (autoTime) setTime(clock + dt * .12);
  for (const f of tick) f(dt, t);
  move(dt); prompts(t);
  sky.position.copy(camera.position);
  n++;
  if (n % 10 === 2) for (const o of distant) o.visible = o.boundingSphere.distanceToPoint(camera.position) < o.userData.far;
  camera.updateMatrixWorld(true);
  if (mirror.on && camera.position.y < 130 && n % 2 === 0) renderMirror();
  // after the mirror, so that shadows are drawn for the visitor's own view
  const every = [6, 2, 1, 1][quality];
  if (n % every === 0 || resun) { camera.getWorldDirection(L3); L3.y = 0; aim(sunNear, L3.normalize().multiplyScalar(NEAR * .5).add(camera.position)); }
  if (n % (every * 6) === 1 || resun) aim(sun, camera.position);
  resun = false;
  renderer.shadowMap.needsUpdate = sunNear.shadow.needsUpdate || sun.shadow.needsUpdate;
  if (n % 10 === 5) surroundings(t);
  grow();
  composer.render(dt);
  frames++; spent += real;
  if (spent > 2.5) {
    fps = frames / spent; frames = spent = 0; mark();
    if (document.visibilityState !== 'visible' || fps < 8) return;      // under 8 the browser is pausing the tab, not struggling
    if (trial && fps < trial * 1.12) { setQuality(quality + 1); settled = true; }      // less detail did not help, so something else sets the pace
    trial = 0;
    if (rising && ++rising > 3) { if (fps < 50) setQuality(quality - 1); rising = 0; settled = true; }      // the first windows still carry the change itself
    else if (!settled && !rising && !touch && fps > 57 && quality < 2) { rising = 1; setQuality(quality + 1); return; }
    if (!settled && fps < 32 && quality > 0) { trial = fps; setQuality(quality - 1); }
  }
}

// ---------- start ----------
async function main() {
  const a = await loadAll();
  const still = [a.city, a.towers];
  if (SEA) {
    seaFog(); flood(still, a.seaData); sky.material = seaSky(U); landSky.dispose(); clock = 11;
    a.life = new THREE.Group(); for (const o of [...a.sea.children]) if (/^M_/.test(o.name)) a.life.add(o);
    still.push(a.sea);
  }
  glowMap(SEA ? a.data.lights.filter(l => l[2] < 6).concat(a.seaData.lights) : a.data.lights);
  batch(still);
  for (const [x, y, z, rot, cx, cz, hw, hl, h] of a.data.temples) halls.push({ pos: V(x, y, z), rot, mid: V(cx, y, cz), hw, hl, h });
  if (!SEA) spray(a.data.falls);
  buildMovers(a.movers, a.data, a.life, a.seaData, a.folk);
  if (SEA) { player.pos.set(...SEASPOTS[0].at); player.yaw = SEASPOTS[0].yaw; }
  for (const s of spots) {
    if (s.ring) { s.pos = ringPath.p[0].clone(); s.pos.y = .3; s.yaw = halls[1].rot; continue; }
    if (s.stair) { s.pos = stair.path.p[0].clone(); s.pos.y = .3; continue; }
    if (s.hall === undefined) { s.pos = s.terrace ? V(...a.data.terraceSpawn) : V(...s.at); continue; }
    const h = halls[s.hall], out = h.hl + 12.5; s.yaw = h.rot; s.pos = V(h.mid.x + Math.sin(h.rot) * out, .3, h.mid.z + Math.cos(h.rot) * out); s.info = [s.pos.x, 0, s.pos.z, 5];
  }
  bindUI();
  setPicture(picture);
  setMist(parseInt(keep('mist')));
  for (const f of tick) f(.016, 0);
  addEventListener('resize', resize);
  move(.016);
  await renderer.compileAsync(scene, camera);
  // time a few real frames, including the GPU, and start at a level this device can hold
  const gl = renderer.getContext(), px = new Uint8Array(4), cost = k => { let s = 0; for (let i = 0; i < k; i++) { if (i === 2) s = performance.now(); frame(performance.now()); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); } return (performance.now() - s) / (k - 2); };
  cost(6);      // the first frames only fill the graphics memory
  let ms = cost(10);
  while (!picture && ms > 30 && quality > 0) { setQuality(quality - 1); ms = cost(6); }
  frames = spent = 0;
  renderer.setAnimationLoop(frame);
  loading.done = true; goLabel(); if (document.activeElement === $('how').querySelector('h2')) $('go').focus();
  setDetail(detail);
  $('view').addEventListener('webglcontextlost', () => { loading.done = false; loading.fail = 'fail'; goLabel(); show($('start'), true); show($('pick'), false); show($('theme'), false); show($('how'), true); });
  window.app = { composer, sell, meditate, climb, get stair() { return stair; }, get ring() { return ringPath; }, get action() { return action; }, get SEA() { return SEA; }, get seaPaths() { return seaPaths; }, interact, cost, halls, vendors, falls, shop, buy, purse, pray, hail, sound, startSound, near, plots, walkersNear: r => walkers.filter(w => w.pos.distanceTo(player.pos) < r), setShow, SHOW, still, readHand, hand, loadHand, startHand, zoom, setLang, player, riders, walkers, setTime, setQuality, setPicture, setDetail, get detail() { return detail; }, pose, cursorAt, board, goTo, spots, renderer, scene, camera, floorAt, tryMove, get fps() { return fps; }, get quality() { return quality; }, get bvh() { return bvh; } };
}
bindStart();
main().catch(e => { console.error(e); loading.fail = 'fail'; goLabel(); });
