function gaugePainter() {
  const canvas=document.createElement('canvas');
  canvas.width=1280;canvas.height=720;
  const gl=canvas.getContext('webgl2',{antialias:false,preserveDrawingBuffer:true});
  const program=shrineProgram(gl,`#version 300 es
    in vec2 position,uv;
    out vec2 coord;
    void main() {
      gl_Position=vec4(position*vec2(1./640.,-1./360.)+vec2(-1.,1.),0.,1.);
      coord=uv;
    }`,`#version 300 es
    precision highp float;
    precision highp int;
    uniform highp sampler2D image,previous,world;
    uniform bool presenting;
    uniform float opacity;
    uniform bool additive;
    in vec2 coord;
    out vec4 color;
    // Mesa's RGBA8 blend multiplies and rounds each contribution independently.
    ivec4 multiplyByte(ivec4 value,int factor) {
      ivec4 product=value*factor;
      return (product+(product>>8)+128)>>8;
    }
    void main() {
      ivec4 destination=ivec4(floor(texelFetch(previous,ivec2(gl_FragCoord.xy),0)*255.+.5));
      ivec4 backdrop=ivec4(floor(texelFetch(world,ivec2(gl_FragCoord.x,720.-gl_FragCoord.y),0)*255.+.5));
      if(presenting) {
        if(destination.a==0) {color=vec4(0);return;}
        // Export premultiplied HUD colors for the browser's final source-over.
        // Remove the backdrop contribution using the browser's byte arithmetic.
        ivec3 contribution=(backdrop.rgb*(255-destination.a)+127)/255;
        color=vec4(clamp(destination.rgb-contribution,ivec3(0),ivec3(destination.a)),destination.a)/255.;
        return;
      }
      vec2 size=vec2(textureSize(image,0));
      vec2 p=floor((coord*size-.5)*256.+.5)/256.;
      vec2 uv=(vec2(p.x,floor(p.y))+.5)/size;
      vec4 a=floor(texture(image,uv)*255.+.5);
      vec4 b=floor(texture(image,uv+vec2(0.,1./size.y))*255.+.5);
      ivec4 source=ivec4(floor(mix(a,b,fract(p.y))+.5));
      int alpha=int(floor(float(source.a)*opacity+.5));
      if(destination.a==0)destination.rgb=backdrop.rgb;
      color=vec4(min(ivec4(255),multiplyByte(ivec4(source.rgb,255),alpha)+
                    (additive?destination:multiplyByte(destination,255-alpha))))/255.;
    }`);
  gl.useProgram(program);
  const opacity=gl.getUniformLocation(program,'opacity');
  const additive=gl.getUniformLocation(program,'additive');
  const presenting=gl.getUniformLocation(program,'presenting');
  gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
  for(const [name,offset] of [['position',0],['uv',8]]) {
    const location=gl.getAttribLocation(program,name);
    gl.enableVertexAttribArray(location);
    gl.vertexAttribPointer(location,2,gl.FLOAT,false,16,offset);
  }
  gl.uniform1i(gl.getUniformLocation(program,'previous'),1);
  gl.activeTexture(gl.TEXTURE1);
  gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());
  gl.texStorage2D(gl.TEXTURE_2D,1,gl.RGBA8,1280,720);
  gl.activeTexture(gl.TEXTURE2);
  gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);
  gl.uniform1i(gl.getUniformLocation(program,'world'),2);
  gl.activeTexture(gl.TEXTURE0);
  const textures=new WeakMap();
  const backdrop=document.createElement('canvas');
  backdrop.width=1280;backdrop.height=720;
  const context=backdrop.getContext('2d');
  return {
    canvas,
    begin(scenery,actors) {
      context.drawImage(scenery,0,0);context.drawImage(actors,0,0);
      gl.activeTexture(gl.TEXTURE2);
      gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,backdrop);
      gl.activeTexture(gl.TEXTURE0);
      gl.uniform1i(presenting,0);
      gl.clear(gl.COLOR_BUFFER_BIT);
    },
    draw(image,sx,sy,w,h,dx,dy,dw,dh,matrix,alpha,blend) {
      let texture=textures.get(image);
      if(!texture) {
        texture=gl.createTexture();textures.set(image,texture);
        gl.bindTexture(gl.TEXTURE_2D,texture);
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
        gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,image);
      } else gl.bindTexture(gl.TEXTURE_2D,texture);
      const vertices=[],xs=[],ys=[];
      for(const [u,v] of [[0,0],[1,0],[0,1],[1,1]]) {
        const x=dx+dw*u,y=dy+dh*v;
        const px=matrix.a*x+matrix.c*y+matrix.e,py=matrix.b*x+matrix.d*y+matrix.f;
        xs.push(px);ys.push(py);
        vertices.push(px,py,(sx+w*u)/image.width,(sy+h*v)/image.height);
      }
      const x=Math.max(0,Math.floor(Math.min(...xs))),y=Math.max(0,Math.floor(Math.min(...ys)));
      const right=Math.min(1280,Math.ceil(Math.max(...xs))),bottom=Math.min(720,Math.ceil(Math.max(...ys)));
      if(right<=x || bottom<=y)return;
      gl.activeTexture(gl.TEXTURE1);
      gl.copyTexSubImage2D(gl.TEXTURE_2D,0,x,720-bottom,x,720-bottom,right-x,bottom-y);
      gl.activeTexture(gl.TEXTURE0);
      gl.uniform1f(opacity,alpha);gl.uniform1i(additive,blend===2);
      gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(vertices),gl.STREAM_DRAW);
      gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
    },
    finish() {
      gl.activeTexture(gl.TEXTURE1);
      gl.copyTexSubImage2D(gl.TEXTURE_2D,0,0,0,0,0,1280,720);
      gl.activeTexture(gl.TEXTURE0);
      gl.uniform1i(presenting,1);
      gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([0,0,0,0,1280,0,1,0,0,720,0,1,1280,720,1,1]),gl.STREAM_DRAW);
      gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
    }
  };
}
