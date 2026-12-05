function shrineProgram(gl,vertex,fragment) {
  const program=gl.createProgram();
  for(const [type,source] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]) {
    const shader=gl.createShader(type);
    gl.shaderSource(shader,source); gl.compileShader(shader);
    if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(shader));
    gl.attachShader(program,shader); gl.deleteShader(shader);
  }
  gl.linkProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
  return program;
}

function shrineBloom(gl,width,height) {
  function target(w,h,withDepth=false) {
    const texture=gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D,texture);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,w,h,0,gl.RGBA,gl.UNSIGNED_BYTE,null);
    const fbo=gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER,fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,texture,0);
    if(withDepth) {
      const depth=gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER,depth);
      gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT24,w,h);
      gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,depth);
    }
    if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE) throw Error("神社渲染目标创建失败");
    return {fbo,texture,w,h};
  }
  const source=target(width,height,true), bright=target(128,72), blur=target(128,72);
  const post=shrineProgram(gl,`
    attribute vec2 corner;
    varying vec2 uv;
    void main() {uv=corner*0.5+0.5; gl_Position=vec4(corner,0.,1.);}`,`
    precision highp float;
    uniform sampler2D inputImage, glow;
    uniform vec2 stride;
    uniform vec2 blurSize;
    uniform vec2 sourceSize;
    uniform int pass;
    uniform float weights[8];
    varying vec2 uv;
    // Preserve byte precision between the two axes of filtered RGB8 samples.
    // In the isolated retail stage, doubling filtered glow always adds even RGB values.
    vec3 sampleRgb8(sampler2D image,vec2 point,vec2 size) {
      vec2 p=floor((point*size-0.5)*256.+0.5)/256.;
      vec2 uv=(vec2(p.x,floor(p.y))+0.5)/size;
      vec3 a=floor(texture2D(image,uv).rgb*255.+0.5);
      vec3 b=floor(texture2D(image,uv+vec2(0.,1./size.y)).rgb*255.+0.5);
      return floor(mix(a,b,fract(p.y))+0.5)/255.;
    }
    vec4 blurSample(vec2 point) {
      // Retail blur uses a transparent-black BORDER sampler (45eb05).
      // WebGL clamp sampling needs the fractional border-texel coverage.
      vec2 coverage=clamp(point*blurSize+0.5,0.,1.)*
                    clamp((1.-point)*blurSize+0.5,0.,1.);
      return texture2D(inputImage,point)*(coverage.x*coverage.y);
    }
    void main() {
      if(pass==0) {
        vec3 bright=clamp((sampleRgb8(inputImage,uv,sourceSize)-0.7)/0.3,0.,1.);
        gl_FragColor=vec4(bright*0.2,0.2);
      } else if(pass==1) {
        vec4 sum=vec4(0.);
        for(int i=0;i<8;i++) {
          vec2 delta=(float(i)+0.5)*stride;
          sum+=weights[i]*(blurSample(uv-delta)+blurSample(uv+delta));
        }
        gl_FragColor=floor(sum*255.+0.5)/255.;
      } else {
        // Stage render targets store the top row at v=0. Flip at presentation.
        vec2 point=vec2(uv.x,1.-uv.y);
        gl_FragColor=vec4(texture2D(inputImage,point).rgb+2.*sampleRgb8(glow,point,blurSize),1.);
      }
    }`);
  gl.useProgram(post);
  const corners=gl.createVertexArray(); gl.bindVertexArray(corners);
  const triangle=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,triangle);
  gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
  const corner=gl.getAttribLocation(post,"corner");
  gl.enableVertexAttribArray(corner); gl.vertexAttribPointer(corner,2,gl.FLOAT,false,0,0);
  const weights=Array.from({length:8},(_,i)=>Math.exp(-0.5*(2*i+1)**2/30));
  const total=2*weights.reduce((a,b)=>a+b,0);
  gl.uniform1fv(gl.getUniformLocation(post,"weights"),weights.map(w=>w/total));
  gl.uniform1i(gl.getUniformLocation(post,"glow"),1);
  gl.uniform2f(gl.getUniformLocation(post,"blurSize"),bright.w,bright.h);
  gl.uniform2f(gl.getUniformLocation(post,"sourceSize"),width,height);
  const stride=gl.getUniformLocation(post,"stride"), pass=gl.getUniformLocation(post,"pass");
  function select(out) {
    gl.bindFramebuffer(gl.FRAMEBUFFER,out.fbo); gl.viewport(0,0,out.w,out.h);
  }
  function filter(out,input,mode,dx=0,dy=0) {
    select(out); gl.bindTexture(gl.TEXTURE_2D,input.texture);
    gl.uniform1i(pass,mode); gl.uniform2f(stride,dx,dy);
    gl.drawArrays(gl.TRIANGLES,0,3);
  }
  return {
    resetHistory() {
      select(bright);
      gl.clear(gl.COLOR_BUFFER_BIT);
    },
    begin() { select(source); },
    finish() {
      gl.disable(gl.DEPTH_TEST); gl.useProgram(post); gl.bindVertexArray(corners);
      // 45e899 selects normal alpha blending for extraction. The destination
      // retains the preceding vertical blur, so alpha 0.2 is temporal feedback.
      gl.enable(gl.BLEND); gl.blendEquation(gl.FUNC_ADD);
      gl.blendFuncSeparate(gl.ONE,gl.ONE_MINUS_SRC_ALPHA,gl.ONE,gl.ZERO);
      filter(bright,source,0);
      gl.disable(gl.BLEND);
      filter(blur,bright,1,1/bright.w,0);
      filter(bright,blur,1,0,1/blur.h);
      gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D,bright.texture);
      gl.activeTexture(gl.TEXTURE0); filter({fbo:null,w:width,h:height},source,2);
      gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D,null); gl.activeTexture(gl.TEXTURE0);
    }
  };
}

async function loadShrine(canvas,scene) {
  // Projectile blend passes read this backdrop even when the camera is unchanged.
  const gl=canvas.getContext("webgl2",{alpha:false,antialias:false,preserveDrawingBuffer:true});
  if(!gl) return null;
  const program=shrineProgram(gl,`#version 300 es
    in vec3 position;
    in vec2 uv;
    uniform mat4 model;
    uniform vec3 eye;
    uniform float focal;
    uniform vec2 halfViewport;
    out vec2 texcoord;
    void main() {
      vec3 p=(model*vec4(position,1.)).xyz;
      vec3 v=p-eye;
      gl_Position=vec4(-v.x*focal*0.5625,v.y*focal,v.z*1.00000667-2.00000667,v.z);
      if(gl_Position.w>0.) {
        vec2 pixel=(gl_Position.xy*(1./gl_Position.w)+1.)*halfViewport;
        pixel=floor(pixel*256.+0.5)/256.;
        gl_Position.xy=(pixel/halfViewport-1.)*gl_Position.w;
      }
      texcoord=uv;
    }`,`#version 300 es
    precision highp float;
    uniform sampler2D atlas;
    in vec2 texcoord;
    out vec4 color;
    void main() {
      vec2 size=vec2(textureSize(atlas,0));
      vec2 p=floor((texcoord*size-0.5)*256.+0.5)/256.;
      vec2 uv=(vec2(p.x,floor(p.y))+0.5)/size;
      vec4 a=floor(texture(atlas,uv)*255.+0.5);
      vec4 b=floor(texture(atlas,uv+vec2(0.,1./size.y))*255.+0.5);
      // Transparent texels still participate in the stage depth test and writes.
      color=floor(mix(a,b,fract(p.y))+0.5)/255.;
      // Retail RGBA8 blending rounds the source contribution before adding it.
      color.rgb=floor(color.rgb*color.a*255.+0.5)/255.;
    }`);
  const position=gl.getAttribLocation(program,"position"), uv=gl.getAttribLocation(program,"uv");
  const model=gl.getUniformLocation(program,"model"), eye=gl.getUniformLocation(program,"eye");
  const focal=gl.getUniformLocation(program,"focal");
  gl.useProgram(program);
  gl.frontFace(gl.CW);
  gl.uniform2f(gl.getUniformLocation(program,"halfViewport"),canvas.width/2,canvas.height/2);
  gl.enableVertexAttribArray(position); gl.enableVertexAttribArray(uv);
  function buffer(target,base64) {
    const id=gl.createBuffer(); gl.bindBuffer(target,id);
    gl.bufferData(target,Uint8Array.from(atob(base64),c=>c.charCodeAt(0)),gl.STATIC_DRAW);
    return id;
  }
  const meshes=scene.meshes.map(m=>({
    ...m,positions:buffer(gl.ARRAY_BUFFER,m.positions),uv:buffer(gl.ARRAY_BUFFER,m.uv),
    indices:buffer(gl.ELEMENT_ARRAY_BUFFER,m.indices)
  })).sort((a,b)=>a.name<b.name?-1:a.name>b.name?1:0);
  const textures=await Promise.all(scene.textures.map(async url=>{
    const image=new Image(); image.src=url; await image.decode();
    const id=gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D,id);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,image);
    return id;
  }));
  const bloom=shrineBloom(gl,canvas.width,canvas.height);
  let previousX,previousY,previousZ,previousFov;
  function draw(x,y,z,fov) {
    const changed=previousX!==x || previousY!==y || previousZ!==z || previousFov!==fov;
    previousX=x;previousY=y;previousZ=z;previousFov=fov;
    if(changed) {
      bloom.begin(); gl.useProgram(program); gl.bindVertexArray(null);
      gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL);
      gl.enable(gl.CULL_FACE);
      gl.enable(gl.BLEND);
      gl.blendFuncSeparate(gl.ONE,gl.ONE_MINUS_SRC_ALPHA,gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);
      gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
      gl.uniform3f(eye,x,y,z); gl.uniform1f(focal,1/Math.tan(fov/2));
      for(const m of meshes) {
        gl.uniformMatrix4fv(model,false,m.matrix);
        gl.bindBuffer(gl.ARRAY_BUFFER,m.positions); gl.vertexAttribPointer(position,3,gl.FLOAT,false,0,0);
        gl.bindBuffer(gl.ARRAY_BUFFER,m.uv); gl.vertexAttribPointer(uv,2,gl.FLOAT,false,0,0);
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,m.indices);
        for(const [first,count,texture] of m.batches) {
          gl.bindTexture(gl.TEXTURE_2D,textures[texture]); gl.drawElements(gl.TRIANGLES,count,gl.UNSIGNED_SHORT,first*2);
        }
      }
      gl.disable(gl.CULL_FACE);
    }
    bloom.finish();
    return true;
  }
  draw.resetHistory=bloom.resetHistory;
  return draw;
}
