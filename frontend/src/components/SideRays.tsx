import { useEffect, useRef } from 'react'
import type { CSSProperties } from 'react'

const PIXEL_BUDGET = 2_400_000
const TAU = Math.PI * 2
type Origin = 'top-right' | 'top-left' | 'bottom-right' | 'bottom-left' | 'right' | 'left'

export interface SideRaysProps {
  rayColor1?: string; rayColor2?: string; blend?: number; origin?: Origin; speed?: number
  intensity?: number; spread?: number; density?: number; sharpness?: number; tilt?: number
  falloff?: number; glow?: number; saturation?: number; dust?: number; followMouse?: boolean
  mouseInfluence?: number; intro?: boolean; lightMode?: boolean; opacity?: number
  maxDevicePixelRatio?: number; className?: string; style?: CSSProperties
}

const vertex = `#version 300 es
const vec2 p[3]=vec2[3](vec2(-1.,-1.),vec2(3.,-1.),vec2(-1.,3.));
void main(){gl_Position=vec4(p[gl_VertexID],0.,1.);}`
const fragment = `#version 300 es
precision highp float;
uniform vec2 resolution; uniform vec3 colorA,colorB,frame; uniform float time,blend,intensity,spread,density,sharpness,falloff,glow,saturation,dust,opacity,reveal,aim;
out vec4 outColor;
float hash(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),mix(hash(i+vec2(0.,1.)),hash(i+vec2(1.,1.)),f.x),f.y);}
void main(){
 float aspect=resolution.x/resolution.y;vec2 q=(gl_FragCoord.xy-.5*resolution)/resolution.y;if(frame.x>.5)q.x=-q.x;if(frame.y>.5)q.y=-q.y;
 vec2 source=frame.z>.5?vec2(aspect*.5+.42,.3):vec2(aspect*.5+.1,.62);float heading=(frame.z>.5?3.42:-2.48)+aim;vec2 v=q-source;float r=length(v),angle=atan(v.y,v.x)-heading;
 float offset=spread*.22;float fanA=exp(-pow((angle+offset)/spread,2.)*1.4),fanB=exp(-pow((angle-offset)/(spread*1.15),2.)*1.4);float shaftsA=.35+.65*noise(vec2(angle*density+time*.1,time*.12));float shaftsB=.35+.65*noise(vec2(angle*density*.83-time*.07,time*.1+17.));float reach=1./(1.+pow(r/.4,falloff));
 vec3 light=(colorA*fanA*shaftsA*(1.-blend)+colorB*fanB*shaftsB*blend)*2.*reach;vec3 glowColor=mix(colorA,colorB,blend);light+=glowColor*glow*exp(-pow(r/.4,2.));if(dust>0.)light+=glowColor*hash(floor(q*150.+time))*.06*dust*reach;light*=intensity*(1.-smoothstep(reveal*2.6-.45,reveal*2.6,r))*smoothstep(0.,.35,reveal);
 float gray=dot(light,vec3(.2126,.7152,.0722));light=max(mix(vec3(gray),light,saturation),0.);float peak=max(light.r,max(light.g,light.b));float mapped=1.-exp(-peak);vec3 shown=clamp(light*(mapped/max(peak,.0001))*opacity,0.,1.);float alpha=max(shown.r,max(shown.g,shown.b));outColor=vec4(min(shown*alpha,vec3(alpha)),alpha);
}`
const clamp=(v:number,min:number,max:number)=>Math.min(max,Math.max(min,v))
const parse=(hex:string):[number,number,number]=>{const value=/^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(hex.trim())?.[1];if(!value)return[1,1,1];const full=value.length===3?value.replace(/./g,c=>c+c):value;return[0,2,4].map(i=>Number.parseInt(full.slice(i,i+2),16)/255)as[number,number,number]}
const compile=(gl:WebGL2RenderingContext,type:number,source:string)=>{const shader=gl.createShader(type);if(!shader)return null;gl.shaderSource(shader,source);gl.compileShader(shader);if(gl.getShaderParameter(shader,gl.COMPILE_STATUS))return shader;gl.deleteShader(shader);return null}

export function SideRays({rayColor1='#ef4444',rayColor2='#7f1d1d',blend=.6,origin='top-right',speed=2.5,intensity=2,spread=2,density=5,sharpness=.5,tilt=0,falloff=1.6,glow=1,saturation=1,dust=0,followMouse=true,mouseInfluence=.5,intro=true,lightMode=false,opacity=1,maxDevicePixelRatio=2,className='',style}:SideRaysProps){
 const containerRef=useRef<HTMLDivElement>(null),canvasRef=useRef<HTMLCanvasElement>(null)
 void lightMode
 useEffect(()=>{const container=containerRef.current,canvas=canvasRef.current;if(!container||!canvas)return;const gl=canvas.getContext('webgl2',{alpha:true,premultipliedAlpha:true,antialias:false,depth:false,stencil:false,powerPreference:'high-performance'});if(!gl)return;const vs=compile(gl,gl.VERTEX_SHADER,vertex),fs=compile(gl,gl.FRAGMENT_SHADER,fragment),program=vs&&fs?gl.createProgram():null;if(!vs||!fs||!program)return;gl.attachShader(program,vs);gl.attachShader(program,fs);gl.linkProgram(program);gl.deleteShader(vs);gl.deleteShader(fs);if(!gl.getProgramParameter(program,gl.LINK_STATUS)){gl.deleteProgram(program);return}
  const u=(name:string)=>gl.getUniformLocation(program,name);const uniforms=Object.fromEntries(['resolution','colorA','colorB','frame','time','blend','intensity','spread','density','sharpness','falloff','glow','saturation','dust','opacity','reveal','aim'].map(name=>[name,u(name)]))as Record<string,WebGLUniformLocation|null>;const frame:[number,number,number]=origin==='top-left'||origin==='left'?[1,0,origin==='left'?1:0]:origin==='bottom-right'?[0,1,0]:origin==='bottom-left'?[1,1,0]:[0,0,origin==='right'?1:0];const reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;const pointer={x:0,y:0,inside:false},size={width:1,height:1},aim={value:0,velocity:0};let raf=0,last=0,time=Math.random()*100,reveal=intro&&!reduced?0:1,visible=true;
  const resize=()=>{const rect=container.getBoundingClientRect();size.width=Math.max(1,rect.width);size.height=Math.max(1,rect.height);const ratio=Math.min(window.devicePixelRatio||1,maxDevicePixelRatio,Math.sqrt(PIXEL_BUDGET/(size.width*size.height)));canvas.width=Math.round(size.width*ratio);canvas.height=Math.round(size.height*ratio)};
  const draw=(now:number)=>{const dt=clamp((now-last)/1000||0,0,.05);last=now;time+=dt*Math.max(0,speed)*.4*(reduced?.3:1);reveal=Math.min(1,reveal+dt/1.6);let target=0;if(followMouse&&pointer.inside&&!reduced){let x=(pointer.x-size.width/2)/size.height,y=(size.height/2-pointer.y)/size.height;if(frame[0])x=-x;if(frame[1])y=-y;const source=frame[2]?[size.width/size.height*.5+.42,.3]:[size.width/size.height*.5+.1,.62],heading=frame[2]?3.42:-2.48;target=clamp(((((Math.atan2(y-source[1],x-source[0])-heading-tilt*Math.PI/180+Math.PI)%TAU)+TAU)%TAU)-Math.PI,-spread*.225,spread*.225)*mouseInfluence}aim.velocity+=((target-aim.value)*18-aim.velocity*8.49)*dt;aim.value+=aim.velocity*dt;gl.viewport(0,0,canvas.width,canvas.height);gl.useProgram(program);gl.uniform2f(uniforms.resolution,canvas.width,canvas.height);gl.uniform3f(uniforms.colorA,...parse(rayColor1));gl.uniform3f(uniforms.colorB,...parse(rayColor2));gl.uniform3f(uniforms.frame,...frame);gl.uniform1f(uniforms.time,time);gl.uniform1f(uniforms.blend,clamp(blend,0,1));gl.uniform1f(uniforms.intensity,Math.max(0,intensity)*.75);gl.uniform1f(uniforms.spread,clamp(spread,.1,8)*.225);gl.uniform1f(uniforms.density,clamp(density,1,40));gl.uniform1f(uniforms.sharpness,clamp(sharpness,0,1));gl.uniform1f(uniforms.falloff,clamp(falloff,.2,6));gl.uniform1f(uniforms.glow,Math.max(0,glow)*1.2);gl.uniform1f(uniforms.saturation,Math.max(0,saturation));gl.uniform1f(uniforms.dust,clamp(dust,0,1));gl.uniform1f(uniforms.opacity,clamp(opacity,0,1));gl.uniform1f(uniforms.reveal,1-Math.pow(1-reveal,3));gl.uniform1f(uniforms.aim,tilt*Math.PI/180+aim.value);gl.drawArrays(gl.TRIANGLES,0,3);if(visible&&(!reduced||reveal<1||Math.abs(target-aim.value)>.001))raf=requestAnimationFrame(draw)};
  const wake=()=>{if(!raf&&visible){last=performance.now();raf=requestAnimationFrame(draw)}};const move=(event:PointerEvent)=>{const rect=container.getBoundingClientRect();pointer.x=event.clientX-rect.left;pointer.y=event.clientY-rect.top;pointer.inside=event.clientX>=rect.left&&event.clientX<=rect.right&&event.clientY>=rect.top&&event.clientY<=rect.bottom;wake()};const leave=()=>{pointer.inside=false;wake()};const resizeObserver=new ResizeObserver(()=>{resize();wake()}),observer=new IntersectionObserver(entries=>{visible=entries.some(entry=>entry.isIntersecting);if(visible)wake()});resize();resizeObserver.observe(container);observer.observe(container);window.addEventListener('pointermove',move,{passive:true});document.documentElement.addEventListener('pointerleave',leave);wake();return()=>{cancelAnimationFrame(raf);resizeObserver.disconnect();observer.disconnect();window.removeEventListener('pointermove',move);document.documentElement.removeEventListener('pointerleave',leave);gl.deleteProgram(program)}} ,[rayColor1,rayColor2,blend,origin,speed,intensity,spread,density,sharpness,tilt,falloff,glow,saturation,dust,followMouse,mouseInfluence,intro,opacity,maxDevicePixelRatio])
 return <div ref={containerRef} className={`side-rays${className?` ${className}`:''}`} style={style}><canvas ref={canvasRef} className="side-rays__canvas" aria-hidden="true" /></div>
}
