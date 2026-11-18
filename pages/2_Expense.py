"""Expense sharing landing state until the accounting feature is available."""

import streamlit as st

from services.ui import bottom_navigation, page_header


page_header("SHARED EXPENSES", "活動分帳", "聚餐、旅行或社團活動的費用，之後都能在這裡整理")
bottom_navigation("expense")

st.markdown(
    """
    <div class="campus-empty-state">
        <div class="campus-empty-icon">＄</div>
        <div class="campus-eyebrow">即將推出</div>
        <h2>一起出門，帳目也能清楚</h2>
        <p>分帳功能仍在開發中。完成後，你可以建立活動、記下共同支出，
        並直接看見每個人應付的金額。</p>
    </div>
    <div class="campus-feature-grid">
        <div class="campus-feature"><span>01</span><strong>建立活動</strong><p>把參與的人與行程放在一起。</p></div>
        <div class="campus-feature"><span>02</span><strong>記錄支出</strong><p>每筆費用都能找到付款人。</p></div>
        <div class="campus-feature"><span>03</span><strong>查看結算</strong><p>快速了解誰需要付給誰。</p></div>
    </div>
    """,
    unsafe_allow_html=True,
)
