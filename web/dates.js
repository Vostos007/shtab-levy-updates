// Local calendar dates use noon to avoid midnight offset changes.
const LocalDates=(()=>{
function ymd(d){return String(d.getFullYear()).padStart(4,"0")+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0")}
function pd(s){
  const [year,month,day]=s.split("-").map(Number),date=new Date(2000,0,1,12);
  date.setFullYear(year,month-1,day);
  return date;
}
function add(s,n){const d=pd(s);d.setDate(d.getDate()+n);return ymd(d)}
const dow=s=>pd(s).getDay();
function monday(s){const w=dow(s);return add(s,w===0?-6:1-w)}
function eventOccurs(e,d){return e.date&&!(e.skip||[]).includes(d)&&(e.date===d||(e.rep==="w"&&e.date<=d&&dow(e.date)===dow(d)))}
return {ymd,pd,add,dow,monday,eventOccurs};
})();
if(typeof module!=="undefined")module.exports=LocalDates;
