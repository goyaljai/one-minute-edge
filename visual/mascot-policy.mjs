export function selectedMascot(policy,packet,existing){
  if(existing&&!(packet.run_id&&packet.refresh_mascot===packet.run_id))return undefined;
  const pilot=Boolean(packet.run_id&&policy.mascotPilot===packet.run_id);
  const legacyPilot=Boolean(packet.run_id&&policy.rivePilot===packet.run_id);
  const refresh=Boolean(packet.run_id&&packet.refresh_mascot===packet.run_id);
  const configured=pilot?policy.pilotMascot:legacyPilot?'rive':
    refresh&&policy.refreshMascot?policy.refreshMascot:policy.mascot;
  return configured==='rive'||configured==='blender'?configured:undefined;
}
