import assert from 'node:assert/strict';
import {createHash, webcrypto} from 'node:crypto';
import render from './save.mjs';

const payload = new Uint8Array(49 * 1024 * 1024);
for (let i=0; i<payload.length; ++i) payload[i] = i % 251;
const digest = createHash('sha256').update(payload).digest('hex');
const base = {label:'Save Project JSON As…', size_label:'49 MB', picker_id:'project',
  filename:'I Girder 25m.json', mime:'application/json', extension:'.json',
  description:'Project JSON', url:'/media/project.json', size:payload.length, sha256:digest};

async function scenario(mode, metadata=base) {
  const button={}, status={};
  let disk=Buffer.from('existing file'), staged, writes=0, commits=0, aborts=0, calls=0;
  const original = Buffer.from(disk);
  const cancel = new DOMException('Cancelled','AbortError');
  const writer={
    async write(bytes) {
      writes++;
      if (mode==='write-error') throw Error('Disk full');
      staged=Buffer.from(bytes);
      if (mode==='rerun-write') cleanup();
    },
    async close() {
      if (mode==='commit-error') throw Error('Destination locked');
      disk=staged; commits++;
    },
    async abort() { staged=undefined; aborts++; }
  };
  globalThis.window={isSecureContext:mode!=='unsupported',location:{origin:'https://app.test'},
    crypto:webcrypto, showSaveFilePicker(options) {
      calls++;
      assert.equal(options.suggestedName,metadata.filename);
      assert.equal(options.excludeAcceptAllOption,true);
      if(mode==='cancel') throw cancel;
      if(mode==='denied') throw new DOMException('Blocked','SecurityError');
      return Promise.resolve({name: mode==='wrong-type'?'other.txt':metadata.filename,
        createWritable: async options=>{
          assert.equal(options.keepExistingData,false);
          if(mode==='locked') throw Error('File in use');
          return writer;
        }});
    }};
  globalThis.fetch=async (url, options)=>{
    assert.equal(url.origin,'https://app.test');
    assert.equal(options.redirect,'error');
    if(mode==='http-error') return {ok:false,status:404};
    return {ok:true, arrayBuffer:async () => {
      if(mode==='rerun-fetch') cleanup();
      if(mode==='truncated') return new Uint8Array(32).buffer;
      if(mode==='corrupt') {const d=payload.slice();d[0]=255;return d.buffer;}
      return payload.buffer;
    }};
  };
  const cleanup=render({data:metadata,parentElement:{querySelector(s){return s==='.save-button'?button:status;}},
      setTriggerValue(){throw Error('Unexpected backend rerun')},setStateValue(){throw Error('Unexpected backend state')}});
  if(mode==='unsupported'){assert(button.disabled);assert.match(status.textContent,/unavailable/);}
  else {
    const work=button.onclick();
    if(mode==='success') await button.onclick(); // duplicate click ignored
    await work;
    assert.equal(calls,1);
    if(mode==='success'){
      assert.equal(commits,1);assert.equal(writes,1);
      assert(disk.equals(Buffer.from(payload)));
      assert.match(status.textContent,/Saved successfully/);
    } else {
      assert.equal(commits,0);assert(disk.equals(original));
      assert.doesNotMatch(status.textContent,/Saved successfully/);
      if(mode==='cancel')assert.match(status.textContent,/cancelled/);
      if(mode==='commit-error')assert.match(status.textContent,/could not be confirmed/);
      if(['write-error','rerun-write','commit-error'].includes(mode))assert.equal(aborts,1);
      if(!['write-error','rerun-write','commit-error'].includes(mode))assert.equal(writes,0);
    }
  }
  cleanup();
}
for(const mode of ['success','cancel','unsupported','denied','http-error','truncated','corrupt',
    'wrong-type','locked','write-error','commit-error','rerun-fetch','rerun-write']) await scenario(mode);
await scenario('success',{...base,label:'Save Word Report As…',filename:'Report.docx',
  extension:'.docx',mime:'application/vnd.openxmlformats-officedocument.wordprocessingml.document'});
await scenario('success',{...base,label:'Save Report and Appendix A As…',filename:'Report.zip',
  extension:'.zip',mime:'application/zip'});
console.log('all browser action scenarios passed');
