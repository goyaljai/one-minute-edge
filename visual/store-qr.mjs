import QRCode from 'qrcode';
import {pathToFileURL} from 'node:url';

export function listingImage(url){
  return QRCode.toDataURL(url,{margin:4,scale:12,errorCorrectionLevel:'M'});
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
  const data=await listingImage(process.argv[2]);
  process.stdout.write(Buffer.from(data.split(',')[1],'base64'));
}
