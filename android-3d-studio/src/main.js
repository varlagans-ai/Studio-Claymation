import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import './style.css';

const $ = (id) => document.getElementById(id);
const viewport = $('viewport');
const scene = new THREE.Scene(); scene.background = new THREE.Color('#202630');
const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 100); camera.position.set(3.4, 2.6, 5.6);
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false }); renderer.setPixelRatio(Math.min(devicePixelRatio, 1.8)); renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.outputColorSpace = THREE.SRGBColorSpace; viewport.appendChild(renderer.domElement);
const controls = new OrbitControls(camera, renderer.domElement); controls.enableDamping = true; controls.target.set(0,1.25,0); controls.minDistance=2; controls.maxDistance=10;
scene.add(new THREE.HemisphereLight(0xddeaff,0x4b3b35,2.0));
const keyLight = new THREE.DirectionalLight(0xffd5a6,3.0); keyLight.position.set(4,6,4); keyLight.castShadow=true; scene.add(keyLight);
const fillLight = new THREE.DirectionalLight(0x8dbdff,1.2); fillLight.position.set(-4,3,-3); scene.add(fillLight);
const grid = new THREE.GridHelper(10,20,0x596475,0x39414e); grid.position.y=0; scene.add(grid);
const floor = new THREE.Mesh(new THREE.PlaneGeometry(30,30),new THREE.MeshStandardMaterial({color:0x252b35,roughness:1})); floor.rotation.x=-Math.PI/2; floor.position.y=-.015; floor.receiveShadow=true; scene.add(floor);
let character = null, boneHelper = null, selectedBone = null, bones = [], keys = new Map(), restRotations = new Map(), restPositions = new Map(), frame=0, playing=false, lastTime=0, showBones=true;
const clay = new THREE.MeshStandardMaterial({color:0xb66f50,roughness:.92});
const darkClay = new THREE.MeshStandardMaterial({color:0x252832,roughness:.95});
const cream = new THREE.MeshStandardMaterial({color:0xf0d5bd,roughness:.9});
const makeBall=(parent,name,pos,scale,mat=clay)=>{const m=new THREE.Mesh(new THREE.SphereGeometry(1,24,16),mat);m.name=name;m.position.set(...pos);m.scale.set(...scale);m.castShadow=true;m.receiveShadow=true;parent.add(m);return m;};
const makeLimb=(parent,name,a,b,r,mat=clay)=>{const start=new THREE.Vector3(...a),end=new THREE.Vector3(...b),d=end.clone().sub(start);const m=new THREE.Mesh(new THREE.CapsuleGeometry(r,Math.max(.01,d.length()-r*2),5,12),mat);m.name=name;m.position.copy(start.add(end).multiplyScalar(.5));m.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),d.normalize());m.castShadow=true;parent.add(m);return m;};
function buildSample(){
  if(character) scene.remove(character); if(boneHelper) scene.remove(boneHelper); character=new THREE.Group(); character.name='Pocket Clay Character'; bones=[];
  const root=new THREE.Group();root.name='Root';character.add(root);
  const hips=new THREE.Bone();hips.name='Hips';hips.position.y=1.05;root.add(hips);bones.push(hips);
  makeBall(hips,'Pelvis',[0,0,0],[.34,.25,.22],darkClay);
  const spine=new THREE.Bone();spine.name='Spine';spine.position.y=.18;hips.add(spine);bones.push(spine);
  makeBall(spine,'Torso',[0,.3,0],[.43,.52,.27],darkClay);
  const chest=new THREE.Bone();chest.name='Chest';chest.position.y=.48;spine.add(chest);bones.push(chest);
  makeBall(chest,'Neck',[0,.48,0],[.13,.2,.13],clay);
  const head=new THREE.Bone();head.name='Head';head.position.y=.7;chest.add(head);bones.push(head);
  makeBall(head,'HeadMesh',[0,.05,0],[.38,.43,.34],clay);
  makeBall(head,'HairCap',[0,.34,-.02],[.39,.22,.35],darkClay);
  makeBall(head,'LeftEye',[-.14,.12,.3],[.055,.07,.035],cream);makeBall(head,'RightEye',[.14,.12,.3],[.055,.07,.035],cream);
  makeBall(head,'LeftPupil',[-.14,.12,.332],[.025,.035,.014],darkClay);makeBall(head,'RightPupil',[.14,.12,.332],[.025,.035,.014],darkClay);
  makeBall(head,'Nose',[0,.01,.34],[.07,.08,.07],clay);
  const armL=new THREE.Bone();armL.name='LeftArm';armL.position.set(-.43,.35,0);chest.add(armL);bones.push(armL);makeLimb(armL,'UpperArm_L',[0,0,0],[-.02,-.48,0],.13,darkClay);
  const foreL=new THREE.Bone();foreL.name='LeftForearm';foreL.position.set(-.02,-.48,0);armL.add(foreL);bones.push(foreL);makeLimb(foreL,'Forearm_L',[0,0,0],[0,-.42,.01],.105,darkClay);makeBall(foreL,'Hand_L',[0,-.48,.02],[.12,.14,.1],clay);
  const armR=new THREE.Bone();armR.name='RightArm';armR.position.set(.43,.35,0);chest.add(armR);bones.push(armR);makeLimb(armR,'UpperArm_R',[0,0,0],[.02,-.48,0],.13,darkClay);
  const foreR=new THREE.Bone();foreR.name='RightForearm';foreR.position.set(.02,-.48,0);armR.add(foreR);bones.push(foreR);makeLimb(foreR,'Forearm_R',[0,0,0],[0,-.42,.01],.105,darkClay);makeBall(foreR,'Hand_R',[0,-.48,.02],[.12,.14,.1],clay);
  for(const [side,x] of [['Left',-.19],['Right',.19]]){const leg=new THREE.Bone();leg.name=side+'Leg';leg.position.set(x,-.12,0);hips.add(leg);bones.push(leg);makeLimb(leg,side+'Thigh',[0,0,0],[0,-.55,0],.16,darkClay);const shin=new THREE.Bone();shin.name=side+'Shin';shin.position.y=-.55;leg.add(shin);bones.push(shin);makeLimb(shin,side+'LowerLeg',[0,0,0],[0,-.5,.02],.12,darkClay);makeBall(shin,side+'Boot',[0,-.55,.09],[.16,.12,.25],cream);}
  scene.add(character); character.position.y=0; restRotations=new Map(bones.map(b=>[b.name,b.quaternion.clone()]));restPositions=new Map(bones.map(b=>[b.name,b.position.clone()])); boneHelper=new THREE.SkeletonHelper(character); boneHelper.visible=showBones; scene.add(boneHelper); controls.target.set(0,1.25,0); selectedBone=head; updateRigList(); selectBone(head); $('sceneInfo').textContent='Sample clay character · '+bones.length+' rig controls'; $('status').textContent='Sample character loaded';
}
function updateRigList(){const list=$('boneList');list.innerHTML='';bones.forEach(b=>{const btn=document.createElement('button');btn.className='bone-item';btn.innerHTML='<span class="bone-icon">✣</span>'+b.name;btn.onclick=()=>selectBone(b);btn.dataset.bone=b.name;list.append(btn);});}
function selectBone(b){selectedBone=b;$('selectedName').textContent=b?.name||'None';document.querySelectorAll('.bone-item').forEach(x=>x.classList.toggle('selected',x.dataset.bone===b?.name));if(b){['x','y','z'].forEach(axis=>{const v=THREE.MathUtils.radToDeg(b.rotation[axis]);$('rot'+axis.toUpperCase()).value=Math.round(v);$('rot'+axis.toUpperCase()+'Val').textContent=Math.round(v)+'°';const p=b.position[axis];$('pos'+axis.toUpperCase()).value=p;$('pos'+axis.toUpperCase()+'Val').textContent=Number(p).toFixed(2);});}}
function applyRotation(){if(!selectedBone)return;['x','y','z'].forEach(axis=>{const el=$('rot'+axis.toUpperCase());selectedBone.rotation[axis]=THREE.MathUtils.degToRad(Number(el.value));$('rot'+axis.toUpperCase()+'Val').textContent=el.value+'°';const p=$('pos'+axis.toUpperCase());selectedBone.position[axis]=Number(p.value);$('pos'+axis.toUpperCase()+'Val').textContent=Number(p.value).toFixed(2);});}
['X','Y','Z'].forEach(a=>{$('rot'+a).addEventListener('input',applyRotation);$('pos'+a).addEventListener('input',applyRotation);});
function saveKey(){if(!selectedBone)return;const f=Number($('timeline').value);const name=selectedBone.name;if(!keys.has(name))keys.set(name,[]);const arr=keys.get(name);const old=arr.findIndex(k=>k.frame===f);const k={frame:f,rot:selectedBone.rotation.toArray(),pos:selectedBone.position.toArray()};if(old>=0)arr[old]=k;else arr.push(k);arr.sort((a,b)=>a.frame-b.frame);renderMarkers();$('status').textContent='Keyframe saved · '+name+' · frame '+f;}
function renderMarkers(){const box=$('keyMarkers');box.innerHTML='';for(const arr of keys.values())for(const k of arr){const m=document.createElement('i');m.className='key-marker';m.style.left=(k.frame/240*100)+'%';box.append(m);}}
function setFrame(f){frame=Math.max(0,Math.min(240,Number(f)||0));$('timeline').value=frame;$('frameInput').value=frame;for(const b of bones){const arr=keys.get(b.name);if(!arr?.length){const rest=restRotations.get(b.name),pos=restPositions.get(b.name);if(rest)b.quaternion.copy(rest);if(pos)b.position.copy(pos);continue;}let before=null,after=null;for(const k of arr){if(k.frame<=frame)before=k;if(k.frame>=frame){after=k;break;}}if(!before){const rest=restRotations.get(b.name),pos=restPositions.get(b.name);if(rest)b.quaternion.copy(rest);if(pos)b.position.copy(pos);continue;}if(!after)after=before;const t=after.frame===before.frame?0:(frame-before.frame)/(after.frame-before.frame);const q1=new THREE.Quaternion().setFromEuler(new THREE.Euler(...before.rot));const q2=new THREE.Quaternion().setFromEuler(new THREE.Euler(...after.rot));b.quaternion.slerpQuaternions(q1,q2,t);if(before.pos&&after.pos){const p1=new THREE.Vector3(...before.pos),p2=new THREE.Vector3(...after.pos);b.position.lerpVectors(p1,p2,t);}}if(selectedBone)selectBone(selectedBone);}
$('timeline').addEventListener('input',e=>{playing=false;$('playBtn').textContent='▶';setFrame(e.target.value);});
$('frameInput').addEventListener('change',e=>{playing=false;setFrame(e.target.value);});
$('recordBtn').onclick=saveKey;$('toStart').onclick=()=>setFrame(0);$('toEnd').onclick=()=>setFrame(240);
$('playBtn').onclick=()=>{playing=!playing;$('playBtn').textContent=playing?'Ⅱ':'▶';lastTime=performance.now();};
$('homeView').onclick=()=>{camera.position.set(3.4,2.6,5.6);controls.target.set(0,1.25,0);controls.update();};
$('toggleGrid').onclick=()=>{grid.visible=!grid.visible;$('toggleGrid').classList.toggle('active',grid.visible);};
$('toggleBones').onclick=()=>{showBones=!showBones; if(boneHelper)boneHelper.visible=showBones; $('toggleBones').classList.toggle('active',showBones);};
function setPanel(name){document.querySelectorAll('.tab').forEach(t=>t.classList.toggle('active',t.dataset.panel===name));document.querySelectorAll('.panel').forEach(p=>p.classList.toggle('hidden',!p.classList.contains(name+'-panel')));}
document.querySelectorAll('.tab').forEach(t=>t.onclick=()=>setPanel(t.dataset.panel));
function resize(){const w=viewport.clientWidth,h=viewport.clientHeight;camera.aspect=w/Math.max(h,1);camera.updateProjectionMatrix();renderer.setSize(w,h,false);}new ResizeObserver(resize).observe(viewport);resize();
function loop(now){requestAnimationFrame(loop);if(playing){const dt=(now-lastTime)/1000;lastTime=now;setFrame(frame+dt*24);if(frame>=240)setFrame(0);}controls.update();if(boneHelper)boneHelper.update();renderer.render(scene,camera);}requestAnimationFrame(loop);
function loadModel(file){const url=URL.createObjectURL(file);new GLTFLoader().load(url,gltf=>{if(character)scene.remove(character);if(boneHelper)scene.remove(boneHelper);character=gltf.scene;scene.add(character);boneHelper=new THREE.SkeletonHelper(character);boneHelper.visible=showBones;scene.add(boneHelper);bones=[];character.traverse(o=>{if(o.isBone)bones.push(o);});keys.clear();restRotations=new Map(bones.map(b=>[b.name,b.quaternion.clone()]));restPositions=new Map(bones.map(b=>[b.name,b.position.clone()]));frame=0;playing=false;$('playBtn').textContent='▶';updateRigList();selectedBone=bones[0]||null;selectBone(selectedBone);const box=new THREE.Box3().setFromObject(character);const size=box.getSize(new THREE.Vector3());const center=box.getCenter(new THREE.Vector3());character.position.sub(center);controls.target.set(0,size.y*.45,0);camera.position.set(size.x*1.8,size.y*1.1,size.z*2.2);$('sceneInfo').textContent=file.name+' · '+bones.length+' bones';$('status').textContent='Imported '+file.name;URL.revokeObjectURL(url);},undefined,err=>{$('status').textContent='Import failed: '+err.message;URL.revokeObjectURL(url);});}
$('openFile').onclick=$('openFile2').onclick=()=>$('fileInput').click();$('fileInput').onchange=e=>{const f=e.target.files?.[0];if(f)loadModel(f);e.target.value='';};
$('sampleBtn').onclick=()=>{keys.clear();buildSample();renderMarkers();};
$('exportBtn').onclick=()=>{if(!character){$('status').textContent='No model to export';return;}const clipTracks=[];for(const [name,arr] of keys){if(arr.length<1)continue;const times=arr.map(k=>k.frame/24);const values=arr.flatMap(k=>{const q=new THREE.Quaternion().setFromEuler(new THREE.Euler(...k.rot));return [q.x,q.y,q.z,q.w];});clipTracks.push(new THREE.QuaternionKeyframeTrack(name+'.quaternion',times,values));}for(const [name,arr] of keys){if(!arr.length||!arr[0].pos)continue;const times=arr.map(k=>k.frame/24);const values=arr.flatMap(k=>k.pos);clipTracks.push(new THREE.VectorKeyframeTrack(name+'.position',times,values));}const clips=clipTracks.length?[new THREE.AnimationClip('PocketAnimation',-1,clipTracks)]:[];new GLTFExporter().parse(character,result=>{const blob=new Blob([result],{type:'model/gltf-binary'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='pocket-animation.glb';a.click();URL.revokeObjectURL(a.href);$('status').textContent='GLB exported';},err=>{$('status').textContent='Export error: '+err.message;},{binary:true,animations:clips});};
if('serviceWorker' in navigator)window.addEventListener('load',()=>navigator.serviceWorker.register('./sw.js').catch(()=>{}));
buildSample();
