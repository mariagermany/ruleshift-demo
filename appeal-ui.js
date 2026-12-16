'use strict';

(() => {
  const byId = id => document.getElementById(id);
  const times = ['closeAt', 'returnedAt', 'firstAgentAt'];
  const facts = ['customerGreeted', 'differentAgent', 'previousAgentSaidGoodbye', 'transferred'];
  const minuteFormat = new Intl.NumberFormat('ru', { maximumFractionDigits: 3 });
  const form = byId('appeal-form');
  let row = '';

  for (const key of facts) {
    const select = byId(key);
    select.add(new Option('Неизвестно', '', true, true));
    select.add(new Option('Да', 'yes'));
    select.add(new Option('Нет', 'no'));
  }

  function clearResult() {
    row = '';
    byId('outcome').hidden = true;
    byId('result-details').open = false;
    byId('export-details').open = false;
    byId('evidence').hidden = true;
    byId('change-fault').hidden = true;
    byId('fix-appeal-time').hidden = true;
    byId('clarify-appeal-fact').hidden = true;
    delete byId('clarify-appeal-fact').dataset.field;
    for (const id of ['source','quote','effective']) byId(id).textContent = '';
    byId('export').hidden = true;
    byId('reviewed').checked = false;
    byId('copy').disabled = true;
    byId('preview').value = '';
    byId('copy-status').textContent = '';
    byId('clipboard-fallback').hidden = true;
    byId('clipboard-fallback').value = '';
  }

  function normalizeCell(value) {
    return String(value).replace(/[\t\r\n]/g, ' ').trim();
  }

  function clearTimeFeedback() {
    byId('time-input-status').textContent = '';
    for (const id of ['appeal-timezone', ...times, ...times.map(key => key + '-offset')]) {
      byId(id).removeAttribute('aria-invalid');
    }
  }

  function showOverrideCount() {
    const n = times.filter(key => byId(key + '-offset').value.trim()).length;
    byId('time-override-count').textContent = n ? ' (' + n + ')' : '';
  }

  function readAppealTimes() {
    clearTimeFeedback();
    const common = byId('appeal-timezone');
    const parsed = {};
    const issues = new Set();
    for (const key of times) {
      const field = byId(key);
      const override = byId(key + '-offset');
      const zoneField = override.value.trim() ? override : common;
      const offset = zoneField.value.trim().toUpperCase();
      const parts = /^([+-])(\d{2}):([0-5]\d)$/.exec(offset);
      const validOffset = offset === 'Z' || (parts && offset !== '-00:00' &&
        (+parts[2] * 60 + +parts[3]) <= (parts[1] === '-' ? 12 : 14) * 60);
      if (!field.value) {
        field.setAttribute('aria-invalid', 'true');
        issues.add('Заполните дату и время каждого события.');
      }
      if (!validOffset) {
        zoneField.setAttribute('aria-invalid', 'true');
        issues.add(zoneField === common ? 'Проверьте общий часовой пояс. Подходит +03:00 или Z.' :
          'Проверьте отмеченное смещение отдельного события. Подходит +03:00 или Z.');
        if (zoneField !== common) byId('appeal-time-overrides').open = true;
      }
      parsed[key] = field.value && validOffset ? field.value + offset : '';
    }
    byId('time-input-status').textContent = [...issues].join(' ');
    return parsed;
  }

  function evaluate() {
    clearResult();
    const input = { project: 'demo-support', ...readAppealTimes() };
    for (const key of facts) {
      const value = byId(key).value;
      input[key] = value === '' ? null : value === 'yes';
    }

    const result = window.RuleShiftAppeals?.evaluateGreeting(input) || {
      status: 'review', reasons: ['Не удалось загрузить учебное правило. Обновите страницу.']
    };
    const { status, intervals, evidence, reasons } = result;
    const fault = byId('qa-fault').value;
    const disagrees = (status === 'not_required' && fault === 'missing') ||
      (status === 'required' && fault === 'unnecessary');
    const canPrepare = Boolean(disagrees && evidence?.quote && intervals);
    const needsReview = status === 'review' || (disagrees && !canPrepare);
    const timeIssue = form.querySelector('.appeal-times [aria-invalid="true"], #appeal-timezone[aria-invalid="true"]');
    const timeHint = byId('time-input-status')?.textContent.trim();
    byId('fix-appeal-time').hidden = !(needsReview && timeIssue && timeHint);
    const missingFactReason = 'Не хватает сведений о приветствии клиента, предыдущем сотруднике или переводе чата.';
    const clarify = {
      customerGreeted: 'Проверьте, поздоровался ли клиент.',
      differentAgent: 'Проверьте, ответил ли другой оператор.',
      previousAgentSaidGoodbye: 'Проверьте, попрощался ли предыдущий оператор.',
      transferred: 'Проверьте, передали ли чат другому оператору.'
    };
    const blankFact = status === 'review' && reasons?.[0] === missingFactReason
      ? facts.find(key => input[key] === null) : null;
    if (blankFact) {
      byId('clarify-appeal-fact').hidden = false;
      byId('clarify-appeal-fact').dataset.field = blankFact;
    }
    let decision, next;
    if (needsReview) {
      decision = 'Нужно уточнение';
      next = (timeIssue && timeHint) || clarify[blankFact] || reasons?.[0] || 'Уточните факты и редакцию правила. Черновик пока недоступен.';
    } else if (canPrepare) {
      decision = 'Есть основание для апелляции';
      next = 'Сверьте цитату и отметьте проверку. Итог решает QA.';
    } else if (!fault) {
      decision = 'Укажите причину снижения';
      next = 'Выберите, за что сняли баллы. Здесь проверяется только повторное приветствие.';
    } else {
      decision = 'По этой причине основания нет';
      next = status === 'required'
        ? 'Правило требует приветствия. Не готовьте апелляцию за его отсутствие.'
        : 'Эта сверка не подтверждает ошибку в оценке. Проверьте критерий QA вручную.';
    }
    byId('decision').textContent = decision;
    byId('decision').dataset.status = status;
    byId('decision').dataset.tone = needsReview || !fault ? 'review' : canPrepare ? 'viable' : 'neutral';
    byId('change-fault').hidden = needsReview || Boolean(fault);
    byId('next').textContent = next;
    byId('timing').hidden = !intervals;
    if (intervals) {
      byId('return-min').textContent = Number.isFinite(intervals.returnMinutes) ? minuteFormat.format(intervals.returnMinutes) + ' мин' : 'Не рассчитано';
      byId('agent-min').textContent = Number.isFinite(intervals.agentMinutes) ? minuteFormat.format(intervals.agentMinutes) + ' мин' : 'Не рассчитано';
    }
    const reasonList = byId('reasons');
    reasonList.replaceChildren();
    for (const reason of reasons || []) {
      const li = document.createElement('li');
      li.textContent = reason;
      reasonList.append(li);
    }
    reasonList.hidden = !reasonList.children.length;
    byId('result-details').hidden = !(intervals || reasonList.children.length);
    byId('evidence').hidden = !evidence?.quote;
    if (evidence?.quote) {
      byId('evidence-title').textContent = needsReview ? 'Цитата для сверки' : 'Цитата из правила';
      byId('source').textContent = [evidence.source, evidence.version && 'редакция ' + evidence.version].filter(Boolean).join(' · ');
      byId('quote').textContent = evidence.quote || '';
      const fullDate = value => {
        const [date, time = ''] = value.split('T');
        return date.split('-').reverse().join('.') + (time ? ' ' + time.replace(/Z$/, ' UTC') : '');
      };
      byId('effective').textContent = evidence.effectiveFrom
        ? 'Редакция действует с ' + fullDate(evidence.effectiveFrom) +
          (evidence.effectiveTo ? ' до ' + fullDate(evidence.effectiveTo) : '') : '';
    }
    if (canPrepare) {
      const criterion = 'Повторное приветствие';
      const faultText = fault === 'missing' ? 'отсутствие повторного приветствия' : 'повторное приветствие';
      const explanation = 'Учебный пример. Прошу пересмотреть снижение за ' + faultText + '. ' +
        'Клиент вернулся через ' + minuteFormat.format(intervals.returnMinutes) + ' мин после закрытия. Оператор ответил через ' +
        minuteFormat.format(intervals.agentMinutes) + ' мин после закрытия. ' +
        (reasons || []).join(' ') + ' Учебное основание · ' +
        [evidence.source, evidence.version && 'редакция ' + evidence.version].filter(Boolean).join(', ') +
        '. «' + evidence.quote + '»';
      byId('preview').value = normalizeCell(explanation);
      row = ['', '', '', '', criterion, explanation].map(normalizeCell).join('\t');
      byId('export').hidden = false;
    }
    byId('outcome').hidden = false;
    byId('outcome-title').focus({ preventScroll: true });
    byId('outcome').scrollIntoView({ block: 'start', behavior: 'instant' });
  }

  form.addEventListener('submit', event => {
    event.preventDefault();
    evaluate();
  });
  form.addEventListener('reset', () => {
    clearResult();
    clearTimeFeedback();
    byId('appeal-time-overrides').open = false;
    byId('time-override-count').textContent = '';
  });
  form.addEventListener('input', () => {
    clearResult();
    clearTimeFeedback();
    showOverrideCount();
  });
  form.querySelectorAll('[data-example]').forEach(button => button.addEventListener('click', () => {
    const type = button.dataset.example;
    const long = type === 'long';
    byId('appeal-timezone').value = '+03:00';
    for (const key of times) byId(key + '-offset').value = '';
    showOverrideCount();
    byId('appeal-time-overrides').open = false;
    byId('closeAt').value = '2026-12-15T10:00';
    byId('returnedAt').value = type === 'review' ? '2026-12-15T10:29' : '2026-12-15T10:05';
    byId('firstAgentAt').value = type === 'review' ? '2026-12-15T10:31' : '2026-12-15T10:06';
    for (const key of facts) byId(key).value = 'no';
    if (long) byId('customerGreeted').value = 'yes';
    byId('qa-fault').value = 'missing';
    evaluate();
  }));

  byId('fix-appeal-time').addEventListener('click', () => {
    const target = form.querySelector('.appeal-times [aria-invalid="true"], #appeal-timezone[aria-invalid="true"]');
    if (!target) return;
    for (let owner = target.closest('details'); owner; owner = owner.parentElement.closest('details')) owner.open = true;
    target.focus();
  });
  byId('clarify-appeal-fact').addEventListener('click', event => {
    byId(event.currentTarget.dataset.field)?.focus();
  });
  byId('change-fault').addEventListener('click', () => byId('qa-fault').focus());
  byId('reviewed').addEventListener('change', () => {
    const allowed = Boolean(row && byId('reviewed').checked);
    byId('copy').disabled = !allowed;
    if (!allowed) {
      byId('clipboard-fallback').value = '';
      byId('clipboard-fallback').hidden = true;
      byId('copy-status').textContent = '';
    }
  });
  byId('copy').addEventListener('click', async () => {
    if (!row || !byId('reviewed').checked) return;
    const originalRow = row;
    try {
      await navigator.clipboard.writeText(originalRow);
      if (originalRow === row && byId('reviewed').checked) {
        byId('copy-status').textContent = 'Строка скопирована. Вставьте её как значения или обычный текст.';
      }
    } catch {
      if (originalRow !== row || !byId('reviewed').checked) return;
      const fallback = byId('clipboard-fallback');
      fallback.value = originalRow;
      fallback.hidden = false;
      fallback.focus();
      fallback.select();
      byId('copy-status').textContent = 'Автоматическое копирование недоступно. Скопируйте выделенную строку вручную.';
    }
  });
})();
