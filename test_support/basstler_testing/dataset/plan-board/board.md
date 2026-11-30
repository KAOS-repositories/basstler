**A plan shown on its tracking issue**: one table per wave and one column per track, as on the plan site. Tap a frame's copy icon for an item's command, and run it on the model its card names; tap **Notes** to open its notes. On a phone, swipe the table sideways.

#### First wave

<table>
<tr>
<th>Engine</th>
<th>Display</th>
</tr>
<tr>
<td valign="top">

<b><code>landed</code></b>
Landed work
<sub>✅ Done · 🧠 Opus · 🔗 #1</sub>

<hr>

<b><code>underway</code></b>
Work underway
<sub>🟡 In progress · 🎵 Sonnet · 🔗 #2</sub>

<sub>Resume</sub>

```text
/plan-item-resolve board-plan underway
```

<details><summary>Notes</summary>

Builds on what landed.

</details>

</td>
<td valign="top">

<b><code>ready</code></b>
Work ready to start
<sub>⚪ Not started · 🍃 Haiku</sub>

<sub>Start now</sub>

```text
/plan-item-kickoff board-plan ready
```

<hr>

<b><code>waiting</code></b>
Work waiting on two items
<sub>⚪ Not started · ❔ No model</sub>

<sub>Start once ready, underway land</sub>

```text
/plan-item-kickoff board-plan waiting
```

<hr>

<b><code>stuck</code></b>
Stuck &lt;work&gt;
<sub>🔴 Blocked · 🧠 Opus</sub>

<sub>Resolve</sub>

```text
/plan-item-resolve board-plan stuck
```

<details><summary>Notes</summary>

🚧 An upstream release is missing.
</details>

</td>
</tr>
</table>

#### Second wave

<table>
<tr>
<th>Later</th>
</tr>
<tr>
<td valign="top">

<sub>Nothing is planned here yet.</sub>

</td>
</tr>
</table>

---
<sub>Rewritten in place each time the plan or one of its pull requests changes.</sub>
