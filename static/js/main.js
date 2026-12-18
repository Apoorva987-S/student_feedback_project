document.addEventListener("DOMContentLoaded", function () {
  // Interactive radio cards for Participant Question page
  const optionCards = document.querySelectorAll(".option-card");
  const q5CommentsGroup = document.getElementById("q5CommentsGroup");

  if (optionCards.length > 0) {
    const updateSelectedState = () => {
      let selectedValue = "";
      optionCards.forEach((card) => {
        const input = card.querySelector('input[type="radio"]');
        card.style.borderColor = "";
        card.style.backgroundColor = "";
        card.style.color = "";
        if (input && input.checked) {
          selectedValue = input.value;
          card.style.borderColor = card.dataset.color || "#2563eb";
          card.style.backgroundColor = card.dataset.bg || "#eff6ff";
          card.style.color = card.dataset.textColor || "#1e293b";
        }
      });

      if (q5CommentsGroup) {
        if (selectedValue === "Yes") {
          q5CommentsGroup.classList.remove("d-none");
        } else {
          q5CommentsGroup.classList.add("d-none");
        }
      }
    };

    optionCards.forEach((card) => {
      card.addEventListener("click", () => {
        const input = card.querySelector('input[type="radio"]');
        if (input) {
          input.checked = true;
          updateSelectedState();
          const errEl = document.getElementById("clientValidationError");
          if (errEl) errEl.classList.add("d-none");
        }
      });
    });

    updateSelectedState();
  }

  // Client-side validation on Next / Submit (skip when clicking Previous)
  const questionForm = document.getElementById("questionForm");
  if (questionForm) {
    let clickedAction = "next";
    const actionButtons = questionForm.querySelectorAll('button[type="submit"][name="action"]');
    actionButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        clickedAction = btn.value;
      });
    });

    questionForm.addEventListener("submit", function (event) {
      if (clickedAction === "prev") {
        return;
      }
      const selected = questionForm.querySelector('input[name="response"]:checked');
      if (!selected) {
        event.preventDefault();
        const errEl = document.getElementById("clientValidationError");
        if (errEl) {
          errEl.classList.remove("d-none");
        }
      }
    });
  }
});
