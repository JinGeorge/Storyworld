'use strict';

const views = [...document.querySelectorAll('.views button')];
const chapters = [...document.querySelectorAll('.timeline button')];
const articles = [...document.querySelectorAll('article')];
const previous = document.getElementById('prev');
const next = document.getElementById('next');
let chapter = 0;
let perspective = 0;

function display(index, view, jump = false) {
  chapter = index;
  perspective = view;
  views.forEach((tab, i) => tab.setAttribute('aria-pressed', String(view === i)));
  chapters.forEach((tab, i) => tab.setAttribute('aria-current', index === i ? 'step' : 'false'));
  articles.forEach((article, i) => {
    article.hidden = index !== i;
    article.querySelectorAll('.view').forEach((section, j) => { section.hidden = view !== j; });
  });
  previous.disabled = index === 0;
  next.textContent = index < articles.length - 1 ? 'Next chapter →' : 'Back to start ↑';
  if (jump || document.querySelector('.views').getBoundingClientRect().top < 0) {
    articles[index].querySelector('h2').focus({ preventScroll: true });
    document.querySelector('.views').scrollIntoView();
  }
}

views.forEach((tab, i) => tab.onclick = () => display(chapter, i));
chapters.forEach((tab, i) => tab.onclick = () => display(i, perspective));
previous.onclick = () => display(chapter - 1, perspective, true);
next.onclick = () => display((chapter + 1) % articles.length, perspective, true);
display(0, 0);
