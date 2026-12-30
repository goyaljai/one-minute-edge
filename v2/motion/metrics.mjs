// The last weight is the sum of all other tokens, never a candidate itself.
export function exampleChoice(diagram,row) {
  const [a,b]=diagram.weights[row];
  const index=b>a?1:0;
  return {index,token:diagram.continuations[row][index].trim()};
}

export function measureCounts({tp,fp,tn,fn}) {
  const alerts=tp+fp, positives=tp+fn, total=tp+fp+tn+fn;
  const rate=(n,den)=>den?Number((100*n/den).toFixed(1))+'%':'Undefined';
  return {tp,fp,tn,fn,alerts,positives,total,accuracy:rate(tp+tn,total),
    recall:rate(tp,positives),precision:rate(tp,alerts)};
}

// Interleave the classes without altering the population between tests.
export function cases(counts) {
  const {total,positives,tp,fp}=measureCounts(counts);
  let positiveSeen=0,negativeSeen=0;
  return Array.from({length:total},(_,i)=>{
    const positive=Math.floor((i+1)*positives/total)>Math.floor(i*positives/total);
    const alert=positive?positiveSeen++<tp:negativeSeen++<fp;
    const row=Math.floor(i/10);
    return {positive,alert,row,col:(i%10+3*row+1)%10};
  });
}
