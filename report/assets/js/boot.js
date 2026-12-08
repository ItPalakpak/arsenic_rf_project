/* apply the saved theme before the first paint, so the page does not flash */
try{var tp=localStorage.getItem('arsenic-palette'),tm=localStorage.getItem('arsenic-mode');if(tp)document.documentElement.setAttribute('data-palette',tp);if(tm)document.documentElement.setAttribute('data-theme',tm)}catch(e){}
