(() => {
  const $ = (id) => document.getElementById(id);
  const admins = [
    ['Alexander Tucker','alexander.tucker@example.com','Administrator','Active','Just now'],
    ['Justin Gonzalez','justin.gonzalez@example.com','Administrator','Active','Today, 10:42 AM'],
    ['Patrick Oloruntoba','patrick.oloruntoba@example.com','Administrator','Active','Today, 9:18 AM'],
    ['David Ramirez','david.ramirez@example.com','Administrator','Active','Yesterday'],
    ['Omari Edwards','omari.edwards@example.com','Administrator','Active','Just now']
  ];
  let users = [...admins,
    ['Sarah Johnson','sarah.johnson@example.com','Analyst','Active','Today, 11:06 AM'],
    ['Mike Chen','mike.chen@example.com','Viewer','Inactive','Oct 20, 2026'],
    ['Taylor Morgan','taylor.morgan@example.com','Viewer','Active','Oct 25, 2026']
  ].map((u,i) => ({id:i+1,name:u[0],email:u[1],role:u[2],status:u[3],lastActive:u[4]}));
  const escapeHTML = value => String(value).replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  const initials = name => name.trim().split(/\s+/).slice(0,2).map(part => part[0] || '').join('').toUpperCase();
  const toast = message => { const el=$('toast'); el.textContent=message; el.hidden=false; clearTimeout(toast.timer); toast.timer=setTimeout(()=>el.hidden=true,3000); };
  function render() {
    const q=$('userSearch').value.trim().toLowerCase(), role=$('roleFilter').value, status=$('statusFilter').value;
    const filtered=users.filter(u=>(!q || (u.name+' '+u.email).toLowerCase().includes(q)) && (role==='all'||u.role===role) && (status==='all'||u.status===status));
    $('usersTableBody').innerHTML=filtered.map(u=>`<tr>
      <td><div class="user-identity"><span class="user-avatar">${escapeHTML(initials(u.name))}</span><span><strong>${escapeHTML(u.name)}</strong><small>${escapeHTML(u.email)}</small></span></div></td>
      <td><label class="sr-only" for="role-${u.id}">Role for ${escapeHTML(u.name)}</label><select class="role-select" id="role-${u.id}" data-role-id="${u.id}"><option ${u.role==='Administrator'?'selected':''}>Administrator</option><option ${u.role==='Analyst'?'selected':''}>Analyst</option><option ${u.role==='Viewer'?'selected':''}>Viewer</option></select></td>
      <td><span class="status-pill ${u.status.toLowerCase()}">${u.status}</span></td><td>${escapeHTML(u.lastActive)}</td>
      <td><div class="row-actions"><button class="row-action" type="button" data-toggle-id="${u.id}">${u.status==='Active'?'Deactivate':'Activate'}</button><button class="row-action danger" type="button" data-remove-id="${u.id}">Remove</button></div></td></tr>`).join('');
    $('emptyUsers').hidden=filtered.length!==0;
    $('resultsCount').textContent=`Showing ${filtered.length} of ${users.length} users`;
    $('totalUsers').textContent=users.length;
    $('activeUsers').textContent=users.filter(u=>u.status==='Active').length;
    $('adminUsers').textContent=users.filter(u=>u.role==='Administrator').length;
  }
  $('userSearch').addEventListener('input',render); $('roleFilter').addEventListener('change',render); $('statusFilter').addEventListener('change',render);
  $('usersTableBody').addEventListener('change',e=>{const id=Number(e.target.dataset.roleId);if(!id)return;const user=users.find(u=>u.id===id);if(user){user.role=e.target.value;render();toast(`${user.name}'s demo role updated.`);}});
  $('usersTableBody').addEventListener('click',e=>{
    const toggle=e.target.closest('[data-toggle-id]'); const remove=e.target.closest('[data-remove-id]');
    if(toggle){const user=users.find(u=>u.id===Number(toggle.dataset.toggleId));if(user){user.status=user.status==='Active'?'Inactive':'Active';render();toast(`${user.name}'s demo status changed to ${user.status}.`);}}
    if(remove){const user=users.find(u=>u.id===Number(remove.dataset.removeId));if(user && confirm(`Remove ${user.name} from this demo list?`)){users=users.filter(u=>u.id!==user.id);render();toast('Sample user removed from this page.');}}
  });
  $('addUserBtn').addEventListener('click',()=>{ $('addUserForm').reset(); $('userDialog').showModal(); $('newUserName').focus(); });
  const closeDialog=()=>{if($('userDialog').open)$('userDialog').close();};
  $('closeDialogBtn').addEventListener('click',closeDialog); $('cancelAddBtn').addEventListener('click',closeDialog);
  $('userDialog').addEventListener('click',e=>{if(e.target===$('userDialog'))closeDialog();});
  $('addUserForm').addEventListener('submit',e=>{
    e.preventDefault(); const name=$('newUserName').value.trim(),email=$('newUserEmail').value.trim().toLowerCase(),role=$('newUserRole').value;
    if(users.some(u=>u.email.toLowerCase()===email)){toast('A user with that email already exists.');return;}
    users.unshift({id:Math.max(0,...users.map(u=>u.id))+1,name,email,role,status:'Active',lastActive:'Never'});closeDialog();$('userSearch').value='';$('roleFilter').value='all';$('statusFilter').value='all';render();toast('Sample user added to this page.');
  });
  const themeButton=$('themeToggle');
  try { if(localStorage.getItem('safe-ai-theme')==='light')document.body.classList.add('light-mode'); } catch (_) {}
  function updateThemeLabel(){if(themeButton)themeButton.innerHTML=document.body.classList.contains('light-mode')?'☀ <span>Light mode</span>':'☾ <span>Dark mode</span>';}
  if(themeButton){updateThemeLabel();themeButton.addEventListener('click',()=>{document.body.classList.toggle('light-mode');try{localStorage.setItem('safe-ai-theme',document.body.classList.contains('light-mode')?'light':'dark');}catch(_){}updateThemeLabel();});}
  const account=$('accountChip');if(account)account.addEventListener('click',()=>toast('Signed in as Omari Edwards · demo interface.'));
  const signOut=$('signOutBtn');if(signOut)signOut.addEventListener('click',()=>{if(confirm('Return to the login page?'))location.href='login.html';});
  render();
})();
