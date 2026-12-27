// Euler–Maclaurin at N=48, through B10. Intended only for the displayed window.
export function magnitude(sigma:number,t:number):number{
  let re=0,im=0;
  for(let n=1;n<48;n++){
    const a=n**(-sigma),p=-t*Math.log(n);
    re+=a*Math.cos(p);im+=a*Math.sin(p);
  }
  const x=sigma-1,d=x*x+t*t;
  let r=.5+48*x/d,i=-48*t/d,u=1,v=0;
  const c=[1/12,-1/720,1/30240,-1/1209600,1/47900160];
  for(let j=0;j<9;j++){
    const a=(sigma+j)/48,b=t/48;
    [u,v]=[u*a-v*b,u*b+v*a];
    if(j%2===0){r+=c[j/2]*u;i+=c[j/2]*v}
  }
  const p=-t*Math.log(48),a=48**(-sigma)*Math.cos(p),b=48**(-sigma)*Math.sin(p);
  return Math.hypot(re+r*a-i*b,im+r*b+i*a);
}
export const zeros=[14.134725141735,21.022039638772,25.010857580146];
