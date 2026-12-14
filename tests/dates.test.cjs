const test=require("node:test");
const assert=require("node:assert/strict");
const {add,monday,eventOccurs}=require("../web/dates.js");
test("local civil dates",()=>{
  assert.equal(add("2024-02-28",1),"2024-02-29");
  assert.equal(add("2026-03-29",1),"2026-03-30");
  assert.equal(add("2026-11-01",1),"2026-11-02");
  assert.equal(monday("2026-01-04"),"2025-12-29");
  assert.equal(add("0099-12-31",1),"0100-01-01");
});
test("weekly exclusions and lower bound",()=>{
  const e={date:"2026-01-12",rep:"w",skip:["2026-01-19"]};
  for(const d of ["05","13","19"])assert.equal(eventOccurs(e,"2026-01-"+d),false);
  assert.equal(eventOccurs(e,"2026-01-26"),true);
});
