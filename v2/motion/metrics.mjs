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
  // A 10x10 grid can show exact cases up to 100. Larger test sets use a
  // labelled proportional sample; the displayed totals remain exact.
  const shown=Math.min(total,100);
  const shownPositive=Math.round(shown*positives/total);
  const shownTp=Math.min(shownPositive,Math.round(shown*tp/total));
  const shownFp=Math.min(shown-shownPositive,Math.round(shown*fp/total));
  let positiveSeen=0,negativeSeen=0;
  return Array.from({length:shown},(_,i)=>{
    const positive=Math.floor((i+1)*shownPositive/shown)>Math.floor(i*shownPositive/shown);
    const alert=positive?positiveSeen++<shownTp:negativeSeen++<shownFp;
    const row=Math.floor(i/10);
    return {positive,alert,row,col:(i%10+3*row+1)%10};
  });
}
