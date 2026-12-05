// ParallelLayer (PAT kind3), retail553be0: the final two shorts skew
// opposite edges, leaving the texture rectangle unchanged.
function parallelLayerCorners(w,h,dx,dy) {
  const a=Math.fround(dx*-0.5),b=Math.fround(dy*-0.5);
  const c=Math.fround(dx*0.5),d=Math.fround(dy*0.5);
  return [[a,b],[Math.fround(w-c),d],[c,Math.fround(h-d)],[Math.fround(w+c),Math.fround(h+d)]];
}

// Retail 0x50e740 / 0x510500 / 0x50f3f0 for muzzle, recovery and change EFTs.
// Directional quads retain PAT scale; flower axes are evaluated by the VM.
function pointVertices(row,geometry=null,anchor=1) {
  const f=Math.fround;
  // VM transports floats with nine decimal digits. Recover their binary32
  // values before arithmetic, rather than retaining decimal parse residues.
  const [emitter,age,phase,x,y,z,dx,dy,dz,width,height,opacity,color]=
    row.map((value,index)=>index>=3 && index<=11?f(value):value);
  const billboard=geometry==='billboard' || (geometry===null && emitter===2);
  if((geometry!=='rotated' && (emitter<0 || emitter>3)) || phase<1 || phase>3 ||
     (!billboard && geometry!=='rotated' && (dy!==0 || dz!==0 || !dx)))
    throw Error('未实现的点粒子几何');
  const wx=f(dx*width), hy=f((dx<0?-1:1)*height);
  const first=f(y+hy), last=f(y-hy);
  // The retail callback swaps the outer color bytes. Its input-layout builder
  // binds COLOR as R8G8B8A8_UNORM, so the resulting low byte is red.
  const alpha=Math.trunc(Math.min(255,Math.max(0,f((color>>>24)*opacity))));
  const packed=((alpha<<24)|((color&255)<<16)|(color&0xff00)|((color>>>16)&255))>>>0;
  if(geometry==='rotated') {
    const a=row.slice(15,18).map(f),b=row.slice(18,21).map(f),center=[x,y,z];
    const corners=anchor===2?[[-1,2],[1,2],[1,0],[-1,0]]:[[-1,1],[1,1],[1,-1],[-1,-1]];
    return corners.map(([sx,sy])=>[
      ...center.map((v,i)=>f(f(v+sx*a[i])+sy*b[i])),packed]);
  }
  if(billboard) return [[f(x-width),f(y-height),f(z),packed],[f(x+width),f(y-height),f(z),packed],
    [f(x+width),f(y+height),f(z),packed],[f(x-width),f(y+height),f(z),packed]];
  const trailing=geometry==='trailing';
  const start=trailing?f(x-f(wx+wx)):x,end=trailing?x:f(x+f(wx+wx));
  return [[start,first,z,packed],[end,first,z,packed],
          [end,last,z,packed],[start,last,z,packed]];
}

function pointTexturedVertices(row,material) {
  const [baseU,baseV,w,h]=material.uv,f=Math.fround;
  const u=f(row.length>=15?row[13]:baseU),v=f(row.length>=15?row[14]:baseV);
  const uvs=[[f(u),f(v)],[f(u+w),f(v)],[f(u+w),f(v+h)],[f(u),f(v+h)]];
  return pointVertices(row,material.geometry??null,material.anchor??1).map((vertex,index)=>[...vertex,...uvs[index]]);
}

function pointAnimatedVertices(row) {
  // Restricted to emitter 0's 2x2 sheet, loop mode 2 and two-tick cells.
  // 50f460 supplies previous/current/next UVs plus the texture-clock fraction.
  // The initial previous cell equals the current cell until its first rollover.
  const f=Math.fround,frame=Math.round(f(row[13])*2)+2*Math.round(f(row[14])*2);
  const cells=[row[1]<2?frame:(frame+3)%4,frame,(frame+1)%4];
  const corner=[[0,0],[.5,0],[.5,.5],[0,.5]],fraction=(row[1]%2)*.5;
  return pointVertices(row).map((v,i)=>[...v,...cells.flatMap(cell=>
    [f(cell%2*.5+corner[i][0]),f(Math.floor(cell/2)*.5+corner[i][1])]),fraction]);
}

function pointRenderer(sharedCanvas=null) {
  const canvas=sharedCanvas || document.createElement('canvas');
  if(!sharedCanvas){canvas.width=1280;canvas.height=720;}
  // Retail particle target has one sample. Browser-default MSAA adds pixels
  // outside thin quads (e.g. emitter 1 age 7), changing their additive glow.
  const gl=canvas.getContext('webgl2',{preserveDrawingBuffer:true,antialias:false});
  if(!gl) throw Error('点粒子需要 WebGL 2');
  function shader(kind,source) {
    const value=gl.createShader(kind);gl.shaderSource(value,source);gl.compileShader(value);
    if(!gl.getShaderParameter(value,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(value));
    return value;
  }
  const program=gl.createProgram();
  gl.attachShader(program,shader(gl.VERTEX_SHADER,`#version 300 es
    in vec2 p;in vec2 uv;in vec2 uvPrevious;in vec2 uvNext;uniform vec3 camera;
    out vec2 tex;out vec2 previous;out vec2 next;
    void main(){vec2 q=(p-camera.xy)*camera.z;gl_Position=vec4(q.x/640.0-1.0,1.0-q.y/360.0,0,1);tex=uv;previous=uvPrevious;next=uvNext;}`));
  gl.attachShader(program,shader(gl.FRAGMENT_SHADER,`#version 300 es
    precision highp float;uniform sampler2D image;uniform vec4 tint;uniform bool animated;uniform bool screenBlend;
    uniform vec3 weights;in vec2 tex;in vec2 previous;in vec2 next;out vec4 color;
    void main(){vec4 sampleColor=texture(image,tex);
      if(animated)sampleColor=sampleColor*weights.y+texture(image,previous)*weights.x+texture(image,next)*weights.z;
      color=sampleColor*tint;if(screenBlend)color.rgb=color.rgb*color.a;}`));
  gl.linkProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
  const buffer=gl.createBuffer(),attributes=[['p',0],['uv',8],['uvPrevious',16],['uvNext',24]].map(([name,offset])=>[gl.getAttribLocation(program,name),offset]);
  function setup() {
    gl.useProgram(program);gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
    for(const [a,offset] of attributes){gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,2,gl.FLOAT,false,32,offset);}
  }
  const camera=gl.getUniformLocation(program,'camera'),tint=gl.getUniformLocation(program,'tint');
  const animated=gl.getUniformLocation(program,'animated'),weights=gl.getUniformLocation(program,'weights');
  const screenBlend=gl.getUniformLocation(program,'screenBlend');
  const textures=new WeakMap();
  function bind(image,refresh=false) {
    let texture=textures.get(image);
    if(!texture) {
      texture=gl.createTexture();textures.set(image,texture);gl.bindTexture(gl.TEXTURE_2D,texture);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.REPEAT);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.REPEAT);
      refresh=true;
    } else gl.bindTexture(gl.TEXTURE_2D,texture);
    if(refresh) {
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);
      gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,image);
    }
  }
  function draw(vertices) {
    gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(vertices),gl.STREAM_DRAW);
    gl.drawArrays(gl.TRIANGLES,0,vertices.length/8);
  }
  return function(context,rows,atlas,view,firstEmitter=0,lastEmitter=255,firstRow=0,lastRow=rows.length) {
    setup();gl.viewport(0,0,1280,720);
    // Start from the opaque stage, preserving destination alpha while adding RGB.
    if(!sharedCanvas) {
      gl.disable(gl.BLEND);gl.uniform3f(camera,0,0,1);gl.uniform4f(tint,1,1,1,1);gl.uniform1i(animated,0);
      gl.uniform1i(screenBlend,0);
      bind(context.canvas,true);
      const background=[];
      for(const [x,y,u,v] of [[0,0,0,0],[1280,0,1,0],[0,720,0,1],[0,720,0,1],[1280,0,1,0],[1280,720,1,1]])
        background.push(x,y,u,v,u,v,u,v);
      draw(background);
    }
    gl.uniform3f(camera,view[1],view[2],view[3]);
    gl.enable(gl.BLEND);gl.blendEquationSeparate(gl.FUNC_ADD,gl.FUNC_ADD);
    let activeBlend=0;
    for(let i=firstRow;i<lastRow;++i) {
      const row=rows[i];
      if(row[0]<firstEmitter || row[0]>lastEmitter)continue;
      const material=atlas.points[row[0]];
      // EFT materials were checked by the packer. Change GL state per batch.
      if(material.blend!==activeBlend) {
        gl.blendFuncSeparate(material.blend===6?gl.ONE_MINUS_DST_COLOR:gl.SRC_ALPHA,material.blend===1?gl.ONE_MINUS_SRC_ALPHA:gl.ONE,gl.ZERO,gl.ONE);
        gl.uniform1i(screenBlend,material.blend===6?1:0);activeBlend=material.blend;
      }
      const interpolate=material.animated??(row[0]===0);
      const quad=interpolate?pointAnimatedVertices(row):pointTexturedVertices(row,material),color=quad[0][3];
      if(!(color>>>24) || !row[9] || !row[10]) continue;
      const xs=quad.map(v=>(v[0]-view[1])*view[3]),ys=quad.map(v=>(v[1]-view[2])*view[3]);
      if(Math.max(...xs)<=0 || Math.min(...xs)>=1280 || Math.max(...ys)<=0 || Math.min(...ys)>=720)continue;
      bind(atlas.images[material.image]);
      gl.uniform4f(tint,(color&255)/255,(color>>>8&255)/255,(color>>>16&255)/255,(color>>>24)/255);
      gl.uniform1i(animated,interpolate?1:0);
      if(interpolate){const t=quad[0][10];gl.uniform3f(weights,.5*(1-t)*(1-t),.5+t*(1-t),.5*t*t);}
      const vertices=[];
      for(const index of [0,1,2,0,2,3]) {
        const v=quad[index];
        vertices.push(...v.slice(0,2),...(interpolate?[...v.slice(6,8),...v.slice(4,6),...v.slice(8,10)]:[...v.slice(4),...v.slice(4),...v.slice(4)]));
      }
      draw(vertices);
    }
    if(!sharedCanvas) {
      context.save();context.setTransform(1,0,0,1,0,0);
      context.globalCompositeOperation='copy';context.drawImage(canvas,0,0);context.restore();
    }
  };
}

// Native 4f3270 stream: middle, outer and inner bands at each of 65 angles.
function ringVertices(row,buffer=new ArrayBuffer(195*20)) {
  const f=Math.fround,words=new Uint32Array(buffer),values=new Float32Array(buffer);
  const radii=[f(row[5]),f(row[4]),f(row[3])],colors=[row[7],row[8],row[6]],opacity=f(row[2]);
  const packed=colors.map(color=>{
    const alpha=Math.trunc(f((color>>>24)*opacity));
    return ((alpha<<24)|((color&255)<<16)|(color&0xff00)|((color>>>16)&255))>>>0;
  });
  for(let segment=0;segment<=64;++segment) {
    const angle=f(f(360/64*segment)*f(0.01745329238474369));
    for(let band=0;band<3;++band) {
      const i=(3*segment+band)*5;
      values[i]=radii[band];values[i+1]=0;values[i+2]=radii[band];values[i+3]=angle;words[i+4]=packed[band];
    }
  }
  return buffer;
}

// Kind-7 zero-width records submit independent line-list segments (5007a0).
// Payload words retain the native XYZ binary32 bits and RGBA byte order.
function spiralIndices(count) {
  const result=[];
  for(let i=0;i+1<count;++i)for(const n of [1,4,0,4,3,0,0,3,2,3,5,2])result.push(3*i+n);
  return new Uint16Array(result);
}
function sparkRenderer(canvas) {
  const gl=canvas.getContext('webgl2',{preserveDrawingBuffer:true,antialias:false});
  const program=gl.createProgram();
  for(const [kind,source] of [[gl.VERTEX_SHADER,`#version 300 es
    in vec3 p;in vec4 tint;uniform vec3 camera;out vec4 shade;
    void main(){vec2 q=(p.xy-camera.xy)*camera.z;gl_Position=vec4(q.x/640.0-1.0,1.0-q.y/360.0,0,1);shade=tint;}`],
    [gl.FRAGMENT_SHADER,`#version 300 es
    precision highp float;in vec4 shade;out vec4 color;void main(){color=shade;}`]]) {
    const shader=gl.createShader(kind);gl.shaderSource(shader,source);gl.compileShader(shader);
    if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader));
    gl.attachShader(program,shader);
  }
  gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
  const vao=gl.createVertexArray();gl.bindVertexArray(vao);
  const buffer=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
  const p=gl.getAttribLocation(program,'p'),tint=gl.getAttribLocation(program,'tint');
  gl.enableVertexAttribArray(p);gl.vertexAttribPointer(p,3,gl.FLOAT,false,16,0);
  gl.enableVertexAttribArray(tint);gl.vertexAttribPointer(tint,4,gl.UNSIGNED_BYTE,true,16,12);
  const indexBuffer=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,indexBuffer);
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,spiralIndices(19),gl.STATIC_DRAW);
  const camera=gl.getUniformLocation(program,'camera');gl.bindVertexArray(null);
  return function(particles,view,wide=false) {
    const spiral=wide==='spiral';
    const words=[];
    if(!spiral)for(const row of particles) {
      if(wide)for(let i=0;i+16<=row.length;i+=8)for(const index of [0,2,1,1,2,3])
        for(let k=0;k<4;++k)words.push(row[i+4*index+k]);
      else for(let i=0;i+8<=row.length;i+=4)for(let k=0;k<8;++k)words.push(row[i+k]);
    }
    gl.useProgram(program);gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.viewport(0,0,1280,720);
    gl.disable(gl.DEPTH_TEST);gl.disable(gl.CULL_FACE);
    gl.enable(gl.BLEND);gl.blendEquationSeparate(gl.FUNC_ADD,gl.FUNC_ADD);gl.blendFuncSeparate(gl.SRC_ALPHA,spiral?gl.ONE_MINUS_SRC_ALPHA:gl.ONE,gl.ZERO,gl.ONE);
    gl.uniform3f(camera,view[1],view[2],view[3]);
    if(spiral)for(const row of particles) {
      gl.bufferData(gl.ARRAY_BUFFER,new Uint32Array(row),gl.STREAM_DRAW);gl.drawElements(gl.TRIANGLES,12*(row.length/12-1),gl.UNSIGNED_SHORT,0);
    } else {
      gl.bufferData(gl.ARRAY_BUFFER,new Uint32Array(words),gl.STREAM_DRAW);gl.drawArrays(wide?gl.TRIANGLES:gl.LINES,0,words.length/4);
    }
    gl.bindVertexArray(null);
  };
}

function ringRenderer(canvas) {
  const gl=canvas.getContext('webgl2',{preserveDrawingBuffer:true,antialias:false});
  const program=gl.createProgram();
  for(const [kind,source] of [[gl.VERTEX_SHADER,`#version 300 es
    in vec4 p;in vec4 tint;uniform mat4 local;uniform vec3 camera;out vec4 shade;
    void main(){vec4 q=local*vec4(sin(p.w)*p.x,cos(p.w)*p.z,p.y,1);
      vec2 screen=(q.xy-camera.xy)*camera.z;
      gl_Position=vec4(screen.x/640.0-1.0,1.0-screen.y/360.0,q.z/1280.0,1);shade=tint;}`],
    [gl.FRAGMENT_SHADER,`#version 300 es
    precision highp float;in vec4 shade;out vec4 color;void main(){color=shade;}`]]) {
    const shader=gl.createShader(kind);gl.shaderSource(shader,source);gl.compileShader(shader);
    if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader));
    gl.attachShader(program,shader);
  }
  gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
  const vao=gl.createVertexArray();gl.bindVertexArray(vao);
  const vertices=gl.createBuffer(),indices=gl.createBuffer(),data=[];
  // 4effa0 generates 65 sectors; the draw uses the first 64 (768 indices).
  for(let i=0;i<64;++i){const a=3*i;data.push(a+1,a+4,a+3,a+1,a+3,a,a,a+3,a+5,a,a+5,a+2);}
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,indices);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(data),gl.STATIC_DRAW);
  gl.bindBuffer(gl.ARRAY_BUFFER,vertices);
  const p=gl.getAttribLocation(program,'p'),tint=gl.getAttribLocation(program,'tint');
  gl.enableVertexAttribArray(p);gl.vertexAttribPointer(p,4,gl.FLOAT,false,20,0);
  gl.enableVertexAttribArray(tint);gl.vertexAttribPointer(tint,4,gl.UNSIGNED_BYTE,true,20,16);
  const local=gl.getUniformLocation(program,'local'),camera=gl.getUniformLocation(program,'camera');
  const buffer=new ArrayBuffer(195*20);
  gl.bindVertexArray(null);
  return function(rows,view,firstRow=0,lastRow=rows.length) {
    gl.useProgram(program);gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,vertices);gl.viewport(0,0,1280,720);
    gl.disable(gl.DEPTH_TEST);gl.disable(gl.CULL_FACE);
    gl.enable(gl.BLEND);gl.blendEquationSeparate(gl.FUNC_ADD,gl.FUNC_ADD);gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE,gl.ZERO,gl.ONE);
    gl.uniform3f(camera,view[1],view[2],view[3]);
    for(let i=firstRow;i<lastRow;++i) {
      const row=rows[i];
      if(row[1]===0 || row[1]===4)continue;
      gl.uniformMatrix4fv(local,false,row.slice(9));
      gl.bufferData(gl.ARRAY_BUFFER,ringVertices(row,buffer),gl.STREAM_DRAW);gl.drawElements(gl.TRIANGLES,768,gl.UNSIGNED_SHORT,0);
    }
    gl.bindVertexArray(null);
  };
}

// Kind-3 type-2 stream (4f1620), retaining the VM's polar vertices and matrix.
function hitRingVertices(row,buffer=new ArrayBuffer(195*28),polarBuffer=new ArrayBuffer(195*20)) {
  const polar=new Uint32Array(ringVertices(row,polarBuffer)),words=new Uint32Array(buffer),values=new Float32Array(buffer);
  for(let segment=0;segment<=64;++segment)for(let band=0;band<3;++band) {
    const n=3*segment+band;
    for(let k=0;k<5;++k)words[7*n+k]=polar[5*n+k];
    values[7*n+5]=segment*(8/64);values[7*n+6]=band===0?.5:band===1?0:1;
  }
  return buffer;
}
// Dash rings retain native band geometry and binary32 UV addition order.
function dashRingVertices(row,buffer=new ArrayBuffer(99*28)) {
  const f=Math.fround,words=new Uint32Array(buffer),values=new Float32Array(buffer);
  const segments=row[3],step=f(f(8/segments)*f(row[6]));let u=f(row[4]);
  for(let sector=0;sector<=segments;++sector) {
    const angle=f(f(f(360/segments)*sector)*f(0.01745329238474369));
    for(let band=0;band<3;++band) {
      const n=3*sector+band,b=band===0?1:band===1?2:0,color=row[17+b]>>>0;
      values[7*n]=row[8+3*b];values[7*n+1]=row[9+3*b];values[7*n+2]=row[10+3*b];values[7*n+3]=angle;
      const a=Math.trunc(f(f(color>>>24)*f(row[2])));
      words[7*n+4]=((color&0xff00)|(color>>>16&255)|((color&255)<<16)|(a<<24))>>>0;
      values[7*n+5]=u;values[7*n+6]=f(f((band===0?.5:band===1?0:1)*f(row[7]))+f(row[5]));
    }
    u=f(u+step);
  }
  return buffer;
}
function dashRingRenderer(canvas,image) {return hitRingRenderer(canvas,image,32,dashRingVertices,20);}
function hitRingRenderer(canvas,image,segments=64,vertices=hitRingVertices,matrixOffset=9) {
  const gl=canvas.getContext('webgl2',{preserveDrawingBuffer:true,antialias:false});
  const program=gl.createProgram();
  for(const [kind,source] of [[gl.VERTEX_SHADER,`#version 300 es
    in vec4 p;in vec4 tint;in vec2 uv;uniform mat4 local;uniform vec3 camera;out vec4 shade;out vec2 tex;
    void main(){vec4 q=local*vec4(sin(p.w)*p.x,p.y,cos(p.w)*p.z,1);
      vec2 screen=(q.xy-camera.xy)*camera.z;
      gl_Position=vec4(screen.x/640.0-1.0,1.0-screen.y/360.0,q.z/1280.0,1);shade=tint;tex=uv;}`],
    [gl.FRAGMENT_SHADER,`#version 300 es
    precision highp float;uniform sampler2D image;in vec4 shade;in vec2 tex;out vec4 color;
    void main(){color=texture(image,tex)*shade;}`]]) {
    const shader=gl.createShader(kind);gl.shaderSource(shader,source);gl.compileShader(shader);
    if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader));
    gl.attachShader(program,shader);
  }
  gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
  const vao=gl.createVertexArray();gl.bindVertexArray(vao);
  const buffer=gl.createBuffer(),indices=gl.createBuffer(),data=[];
  for(let i=0;i<segments;++i){const a=3*i;data.push(a+1,a+4,a+3,a+1,a+3,a,a,a+3,a+5,a,a+5,a+2);}
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,indices);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(data),gl.STATIC_DRAW);
  gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
  for(const [name,size,type,normalized,offset] of [['p',4,gl.FLOAT,false,0],['tint',4,gl.UNSIGNED_BYTE,true,16],['uv',2,gl.FLOAT,false,20]]) {
    const index=gl.getAttribLocation(program,name);gl.enableVertexAttribArray(index);gl.vertexAttribPointer(index,size,type,normalized,28,offset);
  }
  const texture=gl.createTexture();gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,texture);
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,image);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.REPEAT);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.REPEAT);
  const local=gl.getUniformLocation(program,'local'),camera=gl.getUniformLocation(program,'camera'),sampler=gl.getUniformLocation(program,'image');
  const vertexBuffer=new ArrayBuffer((segments+1)*3*28),polarBuffer=new ArrayBuffer((segments+1)*3*20);
  gl.bindVertexArray(null);
  return function(rows,view) {
    gl.useProgram(program);gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.viewport(0,0,1280,720);
    gl.disable(gl.DEPTH_TEST);gl.disable(gl.CULL_FACE);
    gl.enable(gl.BLEND);gl.blendEquationSeparate(gl.FUNC_ADD,gl.FUNC_ADD);gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE,gl.ZERO,gl.ONE);
    gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,texture);gl.uniform1i(sampler,0);
    gl.uniform3f(camera,view[1],view[2],view[3]);
    for(const row of rows) {
      gl.uniformMatrix4fv(local,false,row.slice(matrixOffset));
      gl.bufferData(gl.ARRAY_BUFFER,vertices(row,vertexBuffer,polarBuffer),gl.STREAM_DRAW);gl.drawElements(gl.TRIANGLES,segments*12,gl.UNSIGNED_SHORT,0);
    }
    gl.bindVertexArray(null);
  };
}
