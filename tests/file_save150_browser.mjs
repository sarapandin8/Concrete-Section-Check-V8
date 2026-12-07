import assert from 'node:assert/strict';
import {createHash, webcrypto} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {gunzipSync} from 'node:zlib';
import render from './save.mjs';
const samples=JSON.parse(readFileSync(new URL('./payload.json',import.meta.url)));
const bytesFor=data => data.encoding==='gzip'?gunzipSync(Buffer.from(data.base64,'base64')):Buffer.from(data.base64,'base64');
globalThis.fetch=()=>{throw Error('No HTTP fetch permitted')};
async function scenario(mode,originalData){
  const expected=bytesFor(originalData);
  const data={...originalData};
  if(mode==='truncated')data.size--;
  if(mode==='corrupt')data.sha256='0'.repeat(64);
  const button={},link={},status={};let disk=Buffer.from('original file'),stage,writes=0,commits=0,aborts=0,calls=0;
  const old=Buffer.from(disk);
  const writer={
    async write(blob){writes++;if(mode==='write-error')throw Error('Disk full');stage=Buffer.from(await blob.arrayBuffer());if(mode==='rerun-write')cleanup();},
    async close(){if(mode==='commit-error')throw Error('File in use');disk=stage;commits++;},
    async abort(){aborts++;stage=undefined;}
  };
  globalThis.window={isSecureContext:true,crypto:webcrypto};
  if(mode!=='unsupported')window.showSaveFilePicker=async opts=>{
    calls++;assert.equal(opts.suggestedName,data.filename);
    if(mode==='cancel')throw new DOMException('Cancel','AbortError');
    if(mode==='denied')throw new DOMException('Denied','SecurityError');
    return {name:mode==='wrong-type'?'wrong.txt':data.filename,createWritable:async options=>{
      assert.equal(options.keepExistingData,false);
      if(mode==='locked')throw Error('Locked');return writer;
    }};
  };
  const cleanup=render({data,parentElement:{querySelector(s){return s==='.save-button'?button:s==='.save-download'?link:status;}}});
  for(let i=0;i<500&&status.textContent==='Preparing verified file…';i++)await new Promise(r=>setTimeout(r,5));
  if(['truncated','corrupt'].includes(mode)){
    assert(button.disabled);assert(link.hidden);assert.match(status.textContent,/File not ready/);assert.equal(calls,0);
  }else{
    assert.equal(link.hidden,false);assert(link.href.startsWith('blob:'));
    // Read the actual Blob URL through Node's native resolver, not HTTP.
    const {resolveObjectURL}=await import('node:buffer');
    const download=Buffer.from(await resolveObjectURL(link.href).arrayBuffer());
    assert(download.equals(expected));
    if(mode==='unsupported'){assert(button.disabled);}
    else{
      assert.equal(button.disabled,false);const task=button.onclick();if(mode==='success')await button.onclick();await task;assert.equal(calls,1);
      if(mode==='success'){assert.equal(writes,1);assert.equal(commits,1);assert(disk.equals(expected));assert.match(status.textContent,/Saved successfully/);}
      else{assert.equal(commits,0);assert(disk.equals(old));assert.doesNotMatch(status.textContent,/Saved successfully/);
        if(['write-error','commit-error','rerun-write'].includes(mode))assert.equal(aborts,1);}
    }
  }
  cleanup();
}
for(const mode of ['success','cancel','unsupported','denied','truncated','corrupt','wrong-type','locked','write-error','commit-error','rerun-write'])await scenario(mode,samples[0]);
await scenario('success',samples[1]);
console.log('verified payload scenarios passed');
