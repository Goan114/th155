// Native trail geometry: 0x559320, with newest position first.
function trailVertices(row,rect,image) {
  const half=row[5], count=(row.length-6)/2, vertices=[];
  if(count<2) return vertices;
  const [id,u,v,w,h]=rect, f=Math.fround;
  const du=f(w/image.width), dv=f(h/image.height), step=f(dv/(count-1));
  for(let i=0;i<count;i++) {
    const before=Math.max(0,i-1), after=Math.min(count-1,i+1);
    const dx=f(row[6+2*before]-row[6+2*after]);
    const dy=f(row[7+2*before]-row[7+2*after]);
    const length=f(Math.sqrt(f(f(dx*dx)+f(dy*dy))));
    const nx=length?f(f(dy/length)*half):0;
    const ny=length?f(f(-dx/length)*half):0;
    const x=row[6+2*i], y=row[7+2*i], tv=f(f((v+h)/image.height)-f(i*step));
    vertices.push(f(x+nx),f(y+ny),f(u/image.width),tv,
                  f(x-nx),f(y-ny),f(f(u/image.width)+du),tv);
  }
  return vertices;
}

function trailRenderer(sharedCanvas=null) {
  const canvas=sharedCanvas || document.createElement("canvas");
  if(!sharedCanvas){canvas.width=1280;canvas.height=720;}
  const gl=canvas.getContext("webgl2",{preserveDrawingBuffer:true});
  if(!gl) throw Error("弹体拖尾需要 WebGL 2");
  function shader(kind,source) {
    const s=gl.createShader(kind);gl.shaderSource(s,source);gl.compileShader(s);
    if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
    return s;
  }
  const program=gl.createProgram();
  gl.attachShader(program,shader(gl.VERTEX_SHADER,`#version 300 es
    in vec2 p;in vec2 uv;uniform vec3 camera;out vec2 tex;
    void main(){vec2 q=(p-camera.xy)*camera.z;gl_Position=vec4(q.x/640.0-1.0,1.0-q.y/360.0,0,1);tex=uv;}`));
  gl.attachShader(program,shader(gl.FRAGMENT_SHADER,`#version 300 es
    precision highp float;uniform sampler2D image;uniform vec4 tint;in vec2 tex;out vec4 color;
    void main(){color=texture(image,tex)*tint;}`));
  gl.linkProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
  const buffer=gl.createBuffer(),attributes=[["p",0],["uv",8]].map(([name,offset])=>[gl.getAttribLocation(program,name),offset]);
  function setup() {
    gl.useProgram(program);gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
    for(const [a,offset] of attributes){gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,2,gl.FLOAT,false,16,offset);}
  }
  const camera=gl.getUniformLocation(program,"camera"),tint=gl.getUniformLocation(program,"tint"), textures=new WeakMap();
  // Retail blend state 2 is SRC_ALPHA, ONE (0x436744).
  gl.enable(gl.BLEND);gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
  return function(context,rows,atlas,view,options=null) {
    setup();gl.viewport(0,0,1280,720);
    if(!sharedCanvas)gl.clear(gl.COLOR_BUFFER_BIT);
    gl.enable(gl.BLEND);gl.blendEquationSeparate(gl.FUNC_ADD,gl.FUNC_ADD);
    gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE,sharedCanvas?gl.ZERO:gl.ONE,sharedCanvas?gl.ONE:gl.ONE_MINUS_SRC_ALPHA);
    gl.uniform3f(camera,view[1],view[2],view[3]);
    const trail=atlas.trails[options?`${options.motion}/${options.take}`:"2009/6"];
    for(const row of rows) for(const layer of trail.layers) {
      const rect=layer.keys[0],image=atlas.images[atlas.banks[options?options.bank:1][rect[0]]];
      const argb=rect[5],color=options?options.tint:[1,1,1,1];
      gl.uniform4f(tint,(argb>>>16&255)/255*color[0],(argb>>>8&255)/255*color[1],(argb&255)/255*color[2],(argb>>>24)/255*color[3]);
      const vertices=trailVertices(row,rect,image);
      if(!vertices.length) continue;
      let texture=textures.get(image);
      if(!texture) {
        texture=gl.createTexture();textures.set(image,texture);gl.bindTexture(gl.TEXTURE_2D,texture);
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.REPEAT);
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.REPEAT);
        gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);
        gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,image);
      } else gl.bindTexture(gl.TEXTURE_2D,texture);
      gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(vertices),gl.STREAM_DRAW);
      gl.drawArrays(gl.TRIANGLE_STRIP,0,vertices.length/4);
    }
    if(!sharedCanvas) {
      context.save();context.setTransform(1,0,0,1,0,0);
      context.globalCompositeOperation="lighter";context.drawImage(canvas,0,0);context.restore();
    }
  };
}

// Retail 2009 sprite layers include additive and reverse-subtract blend states.
function shotEffectRenderer(sharedCanvas=null) {
  const canvas=sharedCanvas || document.createElement("canvas");
  if(!sharedCanvas){canvas.width=1280;canvas.height=720;}
  const gl=canvas.getContext("webgl2",{preserveDrawingBuffer:true});
  if(!gl) throw Error("弹体效果需要 WebGL 2");
  function shader(kind,source) {
    const s=gl.createShader(kind);gl.shaderSource(s,source);gl.compileShader(s);
    if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
    return s;
  }
  const program=gl.createProgram();
  gl.attachShader(program,shader(gl.VERTEX_SHADER,`#version 300 es
    in vec2 p;in vec2 uv;out vec2 tex;
    void main(){gl_Position=vec4(p.x/640.0-1.0,1.0-p.y/360.0,0,1);tex=uv;}`));
  gl.attachShader(program,shader(gl.FRAGMENT_SHADER,`#version 300 es
    precision highp float;uniform sampler2D image;uniform vec4 tint;in vec2 tex;out vec4 color;
    void main(){color=texture(image,tex)*tint;}`));
  gl.linkProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
  const buffer=gl.createBuffer(),attributes=[["p",0],["uv",8]].map(([name,offset])=>[gl.getAttribLocation(program,name),offset]);
  function setup() {
    gl.useProgram(program);gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
    for(const [a,offset] of attributes){gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,2,gl.FLOAT,false,16,offset);}
  }
  const tint=gl.getUniformLocation(program,"tint"),textures=new WeakMap();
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
    gl.drawArrays(gl.TRIANGLES,0,vertices.length/4);
  }
  return function(context,shots,atlas) {
    setup();gl.viewport(0,0,1280,720);gl.blendEquationSeparate(gl.FUNC_ADD,gl.FUNC_ADD);
    if(!sharedCanvas) {
      gl.disable(gl.BLEND);gl.uniform4f(tint,1,1,1,1);bind(context.canvas,true);
      draw([0,0,0,0,1280,0,1,0,0,720,0,1,0,720,0,1,1280,0,1,0,1280,720,1,1]);
    }
    for(const shot of shots) if(shot[13]===0) {
      const [x,y,t,d,s,r]=shot;
      context.save();context.translate(x,y);context.scale(d*s,shot[17]??s);context.rotate(r);
      const actor=context.getTransform();context.restore();
      for(const [id,u,v,w,h,a,b,c,e,dx,dy,color,blend] of atlas.frames[shot[14]][t][shot[15]]) {
        if(![0,1,2,3].includes(blend)) throw Error("未实现弹体混合方式 "+blend);
        const image=atlas.images[atlas.banks[shot[12]][id]];bind(image);
        gl.uniform4f(tint,(color>>>16&255)/255*(shot[18]??1),(color>>>8&255)/255*(shot[19]??1),(color&255)/255*(shot[20]??1),(color>>>24)/255*(shot[21]??1));
        if(blend===0) gl.disable(gl.BLEND);
        else {
          gl.enable(gl.BLEND);
          gl.blendFuncSeparate(gl.SRC_ALPHA,blend===1?gl.ONE_MINUS_SRC_ALPHA:gl.ONE,gl.ZERO,gl.ONE);
          gl.blendEquationSeparate(blend===3?gl.FUNC_REVERSE_SUBTRACT:gl.FUNC_ADD,gl.FUNC_ADD);
        }
        const vertices=[];
        for(const [px,py] of [[0,0],[w,0],[0,h],[0,h],[w,0],[w,h]]) {
          const lx=a*px+c*py+dx,ly=b*px+e*py+dy;
          vertices.push(actor.a*lx+actor.c*ly+actor.e,actor.b*lx+actor.d*ly+actor.f,
                        (u+px)/image.width,(v+py)/image.height);
        }
        draw(vertices);
      }
    }
    if(!sharedCanvas) {
      context.save();context.setTransform(1,0,0,1,0,0);
      context.globalCompositeOperation="copy";context.drawImage(canvas,0,0);context.restore();
    }
  };
}
