// WebGL2 allocation and timer instrumentation for the independent study page.
export function bufferTracker() {
  const prototype = WebGL2RenderingContext.prototype;
  const native = Object.fromEntries(['bindBuffer','bufferData','deleteBuffer','activeTexture','bindTexture','texStorage2D','texStorage3D','texImage2D',
    'texImage3D','compressedTexImage2D','compressedTexImage3D','deleteTexture','bindRenderbuffer',
    'renderbufferStorage','renderbufferStorageMultisample','deleteRenderbuffer'].map(name => [name,prototype[name]]));
  const buffers = new Map(), textures = new Map(), renderbuffers = new Map();
  const bindings = new WeakMap(), activeUnits = new WeakMap(), textureBindings = new WeakMap(), renderbufferBindings = new WeakMap();
  const now = { bufferBytes:0, imageBytes:0 };
  let peak = { bufferBytes:0, imageBytes:0, trackedBytes:0 };
  let only = null;
  const full = () => ({ ...now, trackedBytes:now.bufferBytes+now.imageBytes });
  function updatePeak() {
    peak.bufferBytes = Math.max(peak.bufferBytes,now.bufferBytes);
    peak.imageBytes = Math.max(peak.imageBytes,now.imageBytes);
    peak.trackedBytes = Math.max(peak.trackedBytes,now.bufferBytes+now.imageBytes);
  }
  function binding(store, context, target, value) {
    if (!store.has(context)) store.set(context,new Map());
    const entries = store.get(context);
    if (value !== undefined) entries.set(target,value);
    return entries.get(target);
  }
  prototype.bindBuffer = function(target, buffer) {
    binding(bindings,this,target,buffer);
    return native.bindBuffer.call(this,target,buffer);
  };
  prototype.bufferData = function(target,data,usage,offset,length) {
    if (this===only) {
      const resource=binding(bindings,this,target);
      if (resource) {
        const bytes=typeof data==='number' ? data :
          (length ? length*data.BYTES_PER_ELEMENT : (data?.byteLength ?? 0)-(offset??0)*(data?.BYTES_PER_ELEMENT??0));
        now.bufferBytes += bytes-(buffers.get(resource)??0);
        buffers.set(resource,bytes);
        updatePeak();
      }
    }
    return native.bufferData.apply(this,arguments);
  };
  prototype.deleteBuffer = function(resource) {
    now.bufferBytes -= buffers.get(resource)??0;
    buffers.delete(resource);
    return native.deleteBuffer.call(this,resource);
  };
  const bpp = new Map([
    [0x1906,1],[0x1907,3],[0x1908,4],[0x1909,1],[0x190a,2],[0x1902,2],
    [0x8229,1],[0x822b,2],[0x8051,3],[0x8058,4],[0x8c41,3],[0x8c43,4],
    [0x822d,2],[0x822e,4],[0x822f,4],[0x8230,8],[0x881b,6],[0x881a,8],[0x8814,16],
    [0x81a5,2],[0x81a6,4],[0x8cac,4],[0x88f0,4],[0x8cad,8],[0x8056,2],[0x8057,2],[0x8d62,2],
  ]);
  const block = new Map([0x83f0,0x83f1,0x8c4c,0x8dbb,0x9274,0x9275,0x8d64].map(code=>[code,8]));
  for (const code of [0x83f2,0x83f3,0x8c4e,0x8c4f,0x8dbd,0x9276,0x9277,0x9278,0x9279,0x8e8c,0x8e8d,0x93b0,0x93d0]) block.set(code,16);
  const unknown = new Set();
  function capacity(format,w,h,d,fallback=0) {
    if (block.has(format)) return Math.ceil(w/4)*Math.ceil(h/4)*d*block.get(format);
    if (bpp.has(format)) return w*h*d*bpp.get(format);
    if (fallback) return fallback;
    unknown.add(format);
    return 0;
  }
  function estimate(resource, storage, key, bytes) {
    if(!resource) return;
    if(!storage.has(resource)) storage.set(resource,new Map());
    const levels=storage.get(resource);
    now.imageBytes+=bytes-(levels.get(key)??0);
    levels.set(key,bytes);
    updatePeak();
  }
  function release(resource,storage) {
    for(const bytes of storage.get(resource)?.values()??[]) now.imageBytes-=bytes;
    storage.delete(resource);
  }
  prototype.activeTexture=function(unit) {
    if(this===only) activeUnits.set(this,unit);
    return native.activeTexture.apply(this,arguments);
  };
  function texture(context,target) {
    const unit=activeUnits.get(context)??context.TEXTURE0;
    const base=target>=0x8515&&target<=0x851a ? 0x8513 : target;
    return binding(textureBindings,context,`${unit}/${base}`);
  }
  prototype.bindTexture=function(target,resource) {
    if(this===only) binding(textureBindings,this,`${(activeUnits.get(this)??this.TEXTURE0)}/${target}`,resource);
    return native.bindTexture.apply(this,arguments);
  };
  for(const [name,is3D] of [['texStorage2D',false],['texStorage3D',true]]) {
    prototype[name]=function(target,levels,format,w,h,d=1) {
      if(this===only) {
        let bytes=0;
        for(let i=0;i<levels;i++){
          bytes+=capacity(format,w,h,d);
          w=Math.max(1,w>>1); h=Math.max(1,h>>1);
          if(is3D&&target===0x806f) d=Math.max(1,d>>1);
        }
        estimate(texture(this,target),textures,'storage',bytes*(target===0x8513?6:1));
      }
      return native[name].apply(this,arguments);
    };
  }
  prototype.texImage2D=function(target,level,format,...rest) {
    if(this===only) {
      const pixels=rest.length>=6 ? rest[5] : rest[2];
      const w=rest.length>=6?rest[0]:pixels?.width, h=rest.length>=6?rest[1]:pixels?.height;
      if(w&&h) estimate(texture(this,target),textures,`${target}/${level}`,capacity(format,w,h,1,pixels?.byteLength));
    }
    return native.texImage2D.apply(this,arguments);
  };
  prototype.texImage3D=function(target,level,format,w,h,d,border,external,type,pixels) {
    if(this===only) estimate(texture(this,target),textures,`${target}/${level}`,capacity(format,w,h,d,pixels?.byteLength));
    return native.texImage3D.apply(this,arguments);
  };
  for(const [name,is3D] of [['compressedTexImage2D',false],['compressedTexImage3D',true]]) {
    prototype[name]=function(target,level,format,w,h,...rest) {
      if(this===only) {
        const d=is3D?rest[0]:1;
        const bytes=rest[is3D?2:1]?.byteLength;
        estimate(texture(this,target),textures,`${target}/${level}`,capacity(format,w,h,d,bytes));
      }
      return native[name].apply(this,arguments);
    };
  }
  prototype.deleteTexture=function(resource){release(resource,textures);return native.deleteTexture.apply(this,arguments);};
  prototype.bindRenderbuffer=function(target,resource){
    if(this===only) binding(renderbufferBindings,this,target,resource);
    return native.bindRenderbuffer.apply(this,arguments);
  };
  prototype.renderbufferStorage=function(target,format,w,h) {
    if(this===only) estimate(binding(renderbufferBindings,this,target),renderbuffers,'storage',capacity(format,w,h,1));
    return native.renderbufferStorage.apply(this,arguments);
  };
  prototype.renderbufferStorageMultisample=function(target,samples,format,w,h) {
    if(this===only) estimate(binding(renderbufferBindings,this,target),renderbuffers,'storage',capacity(format,w,h,samples));
    return native.renderbufferStorageMultisample.apply(this,arguments);
  };
  prototype.deleteRenderbuffer=function(resource){release(resource,renderbuffers);return native.deleteRenderbuffer.apply(this,arguments);};

  return {
    attach: context => { only=context; },
    snapshot: () => ({...full(), unknownFormats:[...unknown]}),
    resetPeak: () => { peak=full(); },
    peak: () => ({...peak}),
  };
}

export function gpuTimer(gl) {
  const ext=gl.getExtension('EXT_disjoint_timer_query_webgl2');
  const queue=[];
  let disjoint=0;
  function poll() {
    if (!ext || !queue.length) return;
    if (gl.getParameter(ext.GPU_DISJOINT_EXT)) {
      disjoint+=queue.length;
      for(const item of queue.splice(0)) gl.deleteQuery(item.query);
      return;
    }
    while(queue.length && gl.getQueryParameter(queue[0].query,gl.QUERY_RESULT_AVAILABLE)) {
      const {query,row}=queue.shift();
      row.gpuMs=gl.getQueryParameter(query,gl.QUERY_RESULT)/1e6;
      gl.deleteQuery(query);
    }
  }
  return {
    get supported(){return Boolean(ext);},
    get disjoint(){return disjoint;},
    draw(draw,row) {
      poll();
      const query=ext&&gl.createQuery();
      if(query) gl.beginQuery(ext.TIME_ELAPSED_EXT,query);
      const t=performance.now();
      try { draw(); } finally {
        row.submitMs=performance.now()-t;
        if(query){
          gl.endQuery(ext.TIME_ELAPSED_EXT);
          queue.push({query,row});
        }
      }
    },
    async drain() {
      for(let i=0;i<180&&queue.length;i++){
        await new Promise(requestAnimationFrame);
        poll();
      }
      const unavailable=queue.length;
      for(const { query } of queue.splice(0)) gl.deleteQuery(query);
      return unavailable;
    },
  };
}

export function decodedBytes(geometries) {
  const buffers=new Set();
  for(const geometry of geometries) {
    for(const a of [geometry.index,...Object.values(geometry.attributes)])
      if(a) buffers.add((a.array??a.data.array).buffer);
  }
  return [...buffers].reduce((size,buffer)=>size+buffer.byteLength,0);
}
