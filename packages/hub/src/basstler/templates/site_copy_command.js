function siteCopyCommand(button, command, succeededLabel, missingLabel) {
  var originalLabel = button.textContent;
  var resetTimeoutMilliseconds = 1800;

  function showResult(className, label) {
    button.classList.remove("action-button-copied", "action-button-failed");
    button.classList.add(className);
    button.textContent = label;
    setTimeout(function () {
      button.classList.remove(className);
      button.textContent = originalLabel;
    }, resetTimeoutMilliseconds);
  }

  function onCopySucceeded() {
    showResult("action-button-copied", succeededLabel);
  }

  function onCopyFailed() {
    showResult("action-button-failed", "Copy failed");
  }

  function copyViaTemporaryTextarea() {
    var textarea = document.createElement("textarea");
    textarea.value = command;
    textarea.style.position = "fixed";
    textarea.style.opacity = "0";
    document.body.appendChild(textarea);
    textarea.focus();
    textarea.select();
    var succeeded = false;
    try {
      succeeded = document.execCommand("copy");
    } catch (error) {
      succeeded = false;
    }
    document.body.removeChild(textarea);
    if (succeeded) {
      onCopySucceeded();
    } else {
      onCopyFailed();
    }
  }

  if (command === null) {
    showResult("action-button-failed", missingLabel);
  } else if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(command).then(onCopySucceeded, copyViaTemporaryTextarea);
  } else {
    copyViaTemporaryTextarea();
  }
}
