// Run in the browser after the selected screen and fonts are ready.
(checkControls) => {
  const issues = new Set();
  const tolerance = 1.25; // CSS pixels, including subpixel rounding at borders
  const rect = el => el.getBoundingClientRect();
  const visible = el => el.getClientRects().length && el.checkVisibility({visibilityProperty:true});
  const name = el => el.id ? '#'+el.id : el.localName + [...el.classList].map(c=>'.'+c).join('');
  const report = (el, issue) => issues.add(name(el.parentElement)+' > '+name(el)+' '+issue);
  const midX = r => r.x+r.width/2;
  const midY = r => r.y+r.height/2;
  const near = (el,a,b,axis,limit=tolerance) => {
    if (!Number.isFinite(a-b) || Math.abs(a-b)>limit) report(el,axis+' offset '+(a-b).toFixed(1)+'px');
  };
  function inside(el,child,box,kind,scrollX=false,scrollY=false) {
    for (const edge of ['left','right','top','bottom']) {
      if (edge==='left'||edge==='right' ? scrollX : scrollY) continue;
      const delta=(child[edge]-box[edge])*(edge==='left'||edge==='top'?-1:1);
      if (delta>tolerance) report(el,kind+' exceeds '+edge+' by '+delta.toFixed(1)+'px');
    }
  }
  const range = document.createRange();
  let checked=0;
  function scan(el) {
    if (!visible(el)) return;
    const box=rect(el), css=getComputedStyle(el);
    checked++;
    const scrollX=['auto','scroll'].includes(css.overflowX);
    const scrollY=['auto','scroll'].includes(css.overflowY);
    // Compare each child to the nearest container. An editable value can scroll internally.
    if (el.matches('input[type=number],input[type=date],input[type=time]') &&
        css.opacity!=='0' && el.value && el.scrollWidth>el.clientWidth+1) report(el,'clipped value');
    if (el.matches('input,textarea,select')) return;
    if (el instanceof SVGSVGElement) {
      const drawing=el.getBBox(), map=el.getScreenCTM();
      if (!drawing.width || !drawing.height) report(el,'empty drawing');
      const center=new DOMPoint(midX(drawing),midY(drawing)).matrixTransform(map);
      near(el,center.x,midX(box),'drawing x');
      near(el,center.y,midY(box),'drawing y');
      if (el.parentElement.matches('.gear,.pref-icon,.date-pick,button:has(> svg:only-child)')) {
        const parent=rect(el.parentElement);
        near(el,midX(box),midX(parent),'icon x');
        near(el,midY(box),midY(parent),'icon y');
      }
      return;
    }
    const inline=css.display==='inline';
    const children=[], text=[];
    for (const node of el.childNodes) {
      if (node.nodeType===Node.TEXT_NODE && node.data.trim()) {
        range.selectNodeContents(node);
        for (const line of range.getClientRects()) if (line.width && line.height) text.push(line);
        continue;
      }
      if (!(node instanceof Element) || !visible(node)) continue;
      const b=rect(node), style=getComputedStyle(node);
      if (b.width && b.height && style.position!=='fixed') {
        if (!inline) inside(node,b,box,'box',scrollX,scrollY);
        if (!['absolute','sticky'].includes(style.position)) children.push({node,b});
      }
      scan(node);
    }
    for (const line of text) inside(el,line,box,'text',scrollX,scrollY||css.webkitLineClamp!=='none');
    if (el.matches('button') && text.length && !children.length && css.textAlign==='center' &&
        getComputedStyle(el,'::after').content==='none' && getComputedStyle(el,'::before').content==='none') {
      const first=text[0],last=text.at(-1);
      near(el,(first.top+last.bottom)/2,midY(box),'label y',2);
      for (const line of text) near(el,midX(line),midX(box),'label x',2);
    }
    const flex=css.display.includes('flex'),grid=css.display.includes('grid');
    for (const [i,{node,b}] of children.entries()) {
      if (flex && css.alignItems==='center' && css.flexWrap==='nowrap' &&
          ['auto','center'].includes(getComputedStyle(node).alignSelf)) {
        const vertical=css.flexDirection.startsWith('row');
        const mid=vertical?midY:midX;
        const padding=vertical ? parseFloat(css.paddingTop)-parseFloat(css.paddingBottom)
                               : parseFloat(css.paddingLeft)-parseFloat(css.paddingRight);
        near(node,mid(b),mid(box)+padding/2,'row center');
      }
      if (!(flex||grid||el.matches('form,section,.card,.wrap'))) continue;
      for (let j=0;j<i;j++) {
        const sibling=children[j];
        const overlapX=Math.min(sibling.b.right,b.right)-Math.max(sibling.b.left,b.left);
        const overlapY=Math.min(sibling.b.bottom,b.bottom)-Math.max(sibling.b.top,b.top);
        if (overlapX>tolerance && overlapY>tolerance) report(node,'overlaps '+name(sibling.node));
      }
    }
  }
  scan(document.body);
  if (!checked || document.documentElement.scrollWidth>innerWidth) issues.add('invalid page width or empty body');
  if(checkControls)checkControls({issues,visible,rect,near,report,midY});
  return {checked,issues:[...issues]};
}
