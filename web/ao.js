// Soft darkening where things meet: under stalls, behind pots, in corners. Reads only the depth picture, at half size.
import * as THREE from 'three';
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js';

const vertexShader = 'varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,1.,1.);}';
const quadMaterial = (uniforms, fragmentShader) => new THREE.ShaderMaterial({ uniforms, vertexShader, fragmentShader, depthTest: false, depthWrite: false });

export class AOPass extends Pass {
  constructor(camera) {
    super();
    this.camera = camera; this.quad = new FullScreenQuad();
    this.half = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: false });
    this.look = { tDepth: { value: null }, P: { value: new THREE.Matrix4() }, px: { value: new THREE.Vector2() }, reach: { value: 260 }, power: { value: 1 } };
    this.find = quadMaterial(this.look, `varying vec2 vUv;uniform sampler2D tDepth;uniform mat4 P;uniform vec2 px;uniform float reach,power;
      vec3 at(vec2 uv){float z=-P[3][2]/(texture2D(tDepth,uv).x*2.-1.+P[2][2]);return vec3((uv*2.-1.)*-z/vec2(P[0][0],P[1][1]),z);}
      void main(){
        vec2 o=vUv-px*.5;      // a half-size pixel sits on the corner of four full ones: aim at the middle of one, or rounding picks a different one per row and draws lines
        vec3 c=at(o);float far=-c.z;if(far>reach){gl_FragColor=vec4(1.,far,0.,1.);return;}
        vec3 l=at(o-vec2(px.x,0.)),r=at(o+vec2(px.x,0.)),d=at(o-vec2(0.,px.y)),u=at(o+vec2(0.,px.y));
        vec3 n=normalize(cross(abs(r.z-c.z)<abs(c.z-l.z)?r-c:c-l,abs(u.z-c.z)<abs(c.z-d.z)?u-c:c-d));
        float R=.75+far*.018,span=min(R*P[1][1]/far*.5,.16),sum=0.;      // wider with distance, so far buildings still sit on the ground
        ivec2 q=ivec2(gl_FragCoord.xy)&3;float turn=float(((q.x+q.y)&3)*4+q.x)/16.*6.2832;      // sixteen turns, evened out by the 4 x 4 blur below
        for(int i=0;i<12;i++){float k=(float(i)+.5)/12.,a=float(i)*2.4+turn;vec3 v=at(o+vec2(cos(a),sin(a))*vec2(px.x/px.y,1.)*span*k)-c;
          float vv=dot(v,v),f=max(1.-vv/(R*R),0.);sum+=f*f*f*max((dot(v,n)-.012-far*.0016)/(vv+.01),0.);}
        gl_FragColor=vec4(mix(1.,pow(max(.22,1.-sum*R*5./12.*.32),1.15),power*smoothstep(reach,reach*.45,far)),far,0.,1.);}`);
    this.join = quadMaterial({ tColor: { value: null }, tHalf: { value: this.half.texture }, tDepth: this.look.tDepth, P: this.look.P, hp: { value: new THREE.Vector2() }, cap: { value: 40 } }, `varying vec2 vUv;uniform sampler2D tColor,tHalf,tDepth;uniform mat4 P;uniform vec2 hp;uniform float cap;
      float sane(float v){return v>0.?min(v,cap):0.;}      // one broken or blinding pixel would be spread over half the picture by the bloom
      void main(){
        float z=P[3][2]/(texture2D(tDepth,vUv).x*2.-1.+P[2][2]),s=0.,w=1e-4;
        for(int i=0;i<4;i++)for(int j=0;j<4;j++){vec2 a=texture2D(tHalf,vUv+(vec2(i,j)-1.5)*hp).xy;float k=exp(-abs(a.y-z)/(.02*z+.04));s+=a.x*k;w+=k;}
        vec4 c=texture2D(tColor,vUv);c.rgb=vec3(sane(c.r),sane(c.g),sane(c.b));float ao=w>.01?s/w:1.;
        gl_FragColor=vec4(c.rgb*mix(ao,1.,smoothstep(1.,5.,max(c.r,max(c.g,c.b)))),c.a);}`);      // lamps stay bright
  }
  setSize(w, h) { this.half.setSize(Math.ceil(w / 2), Math.ceil(h / 2)); this.look.px.value.set(1 / w, 1 / h); this.join.uniforms.hp.value.set(1 / this.half.width, 1 / this.half.height); }
  render(renderer, write, read) {
    this.look.tDepth.value = read.depthTexture; this.look.P.value.copy(this.camera.projectionMatrix); this.join.uniforms.tColor.value = read.texture;
    renderer.setRenderTarget(this.half); this.quad.material = this.find; this.quad.render(renderer);
    renderer.setRenderTarget(this.renderToScreen ? null : write); this.quad.material = this.join; this.quad.render(renderer);
  }
}
