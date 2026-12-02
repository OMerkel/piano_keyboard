/** DOM state transitions for sidebar navigation and modal dialogs. */

/**
 * Opens the settings panel and moves focus into it.
 * @param {object} elements - Panel controls and backdrop.
 */
export function openSettings({ panel, backdrop, menuButton, closeButton }) {
  panel.classList.add("is-open");
  backdrop.classList.add("is-visible");
  panel.inert = false;
  panel.setAttribute("aria-hidden", "false");
  menuButton.setAttribute("aria-expanded", "true");
  menuButton.setAttribute("aria-label", "Close settings");
  closeButton.focus();
}

/**
 * Closes the settings panel and restores focus to its opener.
 * @param {object} elements - Panel controls and backdrop.
 */
export function closeSettings({ panel, backdrop, menuButton }) {
  panel.classList.remove("is-open");
  backdrop.classList.remove("is-visible");
  panel.inert = true;
  panel.setAttribute("aria-hidden", "true");
  menuButton.setAttribute("aria-expanded", "false");
  menuButton.setAttribute("aria-label", "Open settings");
  menuButton.focus();
}

/**
 * Opens a native modal dialog and focuses its close control.
 * @param {HTMLDialogElement} dialog - Dialog to present.
 * @param {HTMLElement} closeButton - Control that receives initial focus.
 */
export function openModalDialog(dialog, closeButton) {
  if (dialog.open) {
    return;
  }

  dialog.showModal();
  closeButton.focus();
}

/**
 * Closes an open native modal dialog.
 * @param {HTMLDialogElement} dialog - Dialog to dismiss.
 */
export function closeModalDialog(dialog) {
  if (dialog.open) {
    dialog.close();
  }
}

/**
 * Closes a modal when the click target is its native backdrop.
 * @param {MouseEvent} event - Click event dispatched by the dialog.
 */
export function closeModalOnBackdrop(event) {
  if (event.target === event.currentTarget) {
    closeModalDialog(event.currentTarget);
  }
}
