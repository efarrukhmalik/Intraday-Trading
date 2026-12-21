const form = document.querySelector('#analysis-form');
const submitButton = form.querySelector('button[type="submit"]');
const progress = document.querySelector('#analysis-progress');

form.addEventListener('submit', () => {
  submitButton.disabled = true;
  progress.hidden = false;
});

window.addEventListener('pageshow', () => {
  submitButton.disabled = false;
  progress.hidden = true;
});
