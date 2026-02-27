import streamlit as st
import pandas as pd
from email_validator import validate_email, EmailNotValidError
import smtplib
from smtplib import SMTPException
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from apscheduler.schedulers.background import BackgroundScheduler
import threading
import time
import uuid
import datetime
import json
import os
from threading import Lock

st.set_page_config(page_title="Agency Email Sender", layout="wide")

DATA_FILE = "email_data.json"

def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r") as f:
                return json.load(f)
        except Exception as e:
            print("Error loading data:", e)
    
    return {
        'smtps': [],
        'templates': [
            {
                'id': str(uuid.uuid4()),
                'name': 'Social Media Marketing Promo',
                'subject': 'Boost Your Brand with Next-Gen Social Media Management',
                'body': 'Hi there,\n\nIs your agency struggling to make an impact on social media? We have the perfect solution for you.\nOur premium Social Media Marketing services are designed to increase engagement, drive traffic, and boost your sales efficiently.\nReply to this email to get a free audit of your social accounts!\n\nBest Regards,\nDigital Services Team'
            },
            {
                'id': str(uuid.uuid4()),
                'name': 'SEO Domination',
                'subject': 'Rank #1 on Google and Multiply Your Traffic',
                'body': 'Hello,\n\nOver 90% of online experiences begin with a search engine. Are your customers finding YOU or your competitors?\nOur expert SEO services provide top-tier on-page and off-page optimization that guarantees growth.\nLet\'s schedule a 15-minute quick call to discuss your growth potential.\n\nBest Regards,\nDigital Services Team'
            },
            {
                'id': str(uuid.uuid4()),
                'name': 'Web Development Offer',
                'subject': 'Upgrade Your Website - Fast, Modern, and Responsive',
                'body': 'Hi,\n\nIf your website is slow, outdated, or not mobile-friendly, you are losing customers.\nWe build highly performant, visually stunning web applications tailored specifically for agencies.\nLet\'s build something great together. Reply for a custom quote.\n\nBest Regards,\nDigital Services Team'
            }
        ],
        'lists': {}, # id -> {'name': name, 'emails': []}
        'campaigns': [] # list of campaign dicts
    }

file_lock = Lock()
def save_data(data):
    with file_lock:
        try:
            with open(DATA_FILE, "w") as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            print("Error saving data:", e)

# Instead of caching, read fresh state on every render frame
def get_state():
    return load_data()

state = get_state()

@st.cache_resource
def get_scheduler():
    scheduler = BackgroundScheduler()
    scheduler.start()
    return scheduler

scheduler = get_scheduler()


def send_campaign(campaign_id):
    print(f"[DEBUG] Starting send_campaign thread for {campaign_id}")
    
    # We must load a fresh copy for the thread to work with
    full_state = load_data()
    
    # Find matching campaign index
    camp_idx = -1
    for i, c in enumerate(full_state['campaigns']):
        if c['id'] == campaign_id:
            camp_idx = i
            break
            
    if camp_idx == -1: return
    camp = full_state['campaigns'][camp_idx]
    
    camp['status'] = 'Running'
    emails = full_state['lists'].get(camp['list_id'], {}).get('emails', [])
    template = next((t for t in full_state['templates'] if t['id'] == camp['template_id']), None)
    smtps = [s for s in full_state['smtps'] if s['id'] in camp['smtp_ids']]
    
    if not emails or not template or not smtps:
        camp['status'] = 'Failed: Missing Resources'
        camp['errors'] = ['Check if the list, template, and SMTP exist.']
        save_data(full_state)
        return

    camp['errors'] = []
    success, failed = 0, 0
    smtp_idx = 0
    
    for email in emails:
        # reload state periodically to check for cancellation
        current_state = load_data()
        current_camp = current_state['campaigns'][camp_idx]
        
        if current_camp.get('status') == 'Cancelled':
            break
            
        # keep our local camp synced with current
        camp = current_camp
            
        current_smtp = smtps[smtp_idx % len(smtps)]
        smtp_idx += 1
        
        try:
            msg = MIMEMultipart()
            msg['From'] = f"{current_smtp['from_name']} <{current_smtp['from_email']}>" if current_smtp.get('from_name') else current_smtp['from_email']
            msg['To'] = email
            msg['Subject'] = template['subject']
            msg.attach(MIMEText(template['body'], 'plain')) # or html depending on need
            
            port = int(current_smtp['port'])
            if port == 465:
                server = smtplib.SMTP_SSL(current_smtp['host'], port)
            else:
                server = smtplib.SMTP(current_smtp['host'], port)
                server.starttls()
                
            server.login(current_smtp['user'], current_smtp['pass'])
            server.send_message(msg)
            server.quit()
            success += 1
        except Exception as e:
            failed += 1
            err_str = str(e)
            print(f"Failed to send to {email}: {err_str}")
            if len(camp['errors']) < 15: 
                camp['errors'].append(f"{email}: {err_str}")
            
        camp['sent'] = success
        camp['failed'] = failed
        current_state['campaigns'][camp_idx] = camp
        save_data(current_state)
        time.sleep(1.5) # delays round-robin sending
        
    # Final check
    final_state = load_data()
    final_camp = final_state['campaigns'][camp_idx]
    if final_camp['status'] == 'Running':
        final_camp['status'] = 'Completed'
        final_state['campaigns'][camp_idx] = final_camp
        
    save_data(final_state)


st.title("Agency Email Auto-Sender")

tabs = st.tabs(["Dashboard", "Leads Upload", "SMTP Management", "Templates", "Campaigns"])

with tabs[0]:
    st.header("Dashboard")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Uploaded Lists", len(state['lists']))
    col2.metric("SMTP Accounts", len(state['smtps']))
    col3.metric("Email Templates", len(state['templates']))
    col4.metric("Campaigns", len(state['campaigns']))
    
    st.subheader("Recent Campaigns")
    if state['campaigns']:
        camp_df = pd.DataFrame(state['campaigns'])
        st.dataframe(camp_df[['name', 'status', 'sent', 'failed', 'total', 'scheduled_time']], width="stretch")
    else:
        st.info("No campaigns yet.")

with tabs[1]:
    st.header("Upload & Clean Leads")
    uploaded_file = st.file_uploader("Upload CSV or Excel with Leads", type=['csv', 'xlsx'])
    
    if uploaded_file is not None:
        try:
            if uploaded_file.name.endswith('.csv'):
                df = pd.read_csv(uploaded_file)
            else:
                df = pd.read_excel(uploaded_file)
                
            st.write("Preview:")
            st.dataframe(df.head(3).astype(str))
            
            email_col = st.selectbox("Select column containing emails", df.columns)
            
            if st.button("Clean & Save List"):
                raw_emails = df[email_col].dropna().astype(str).tolist()
                valid_emails = []
                invalid = 0
                for em in raw_emails:
                    try:
                        valid = validate_email(em.strip(), check_deliverability=False)
                        valid_emails.append(valid.normalized)
                    except EmailNotValidError:
                        invalid += 1
                        
                valid_emails = list(set(valid_emails)) # remove duplicates
                list_id = str(uuid.uuid4())
                
                state['lists'][list_id] = {
                    'name': uploaded_file.name,
                    'emails': valid_emails
                }
                save_data(state)
                
                st.success(f"List saved! Valid unique emails: {len(valid_emails)}")
                st.warning(f"Invalid emails discarded: {invalid}")
                st.info(f"Duplicates discarded: {len(raw_emails) - invalid - len(valid_emails)}")

        except Exception as e:
            st.error(f"Error reading file: {e}")
            
    st.subheader("Saved Lists")
    if state['lists']:
        for l_id, l_data in state['lists'].items():
            st.text(f"ID: {l_id[:8]} | Name: {l_data['name']} | Count: {len(l_data['emails'])}")
            if st.button(f"Delete List {l_id[:8]}", key=f"del_list_{l_id}"):
                del state['lists'][l_id]
                save_data(state)
                st.rerun()

with tabs[2]:
    st.header("SMTP Credentials")
    
    with st.expander("Add New SMTP"):
        host = st.text_input("SMTP Host (e.g. smtp.gmail.com)")
        port = st.number_input("SMTP Port", value=587, step=1)
        user = st.text_input("SMTP Username / Email")
        password = st.text_input("SMTP Password / App Password", type='password')
        from_email = st.text_input("From Email (Optional, defaults to username)")
        from_name = st.text_input("From Name (e.g. Sales Team)")
        
        if st.button("Add SMTP Account"):
            smtp_id = str(uuid.uuid4())
            state['smtps'].append({
                'id': smtp_id,
                'host': host,
                'port': port,
                'user': user,
                'pass': password,
                'from_email': from_email if from_email else user,
                'from_name': from_name
            })
            save_data(state)
            st.success("SMTP added!")
            st.rerun()
            
    st.subheader("Active SMTP Accounts")
    if state['smtps']:
        for s in state['smtps']:
            cols = st.columns([3, 2, 2, 1])
            cols[0].write(f"**{s['user']}**")
            cols[1].write(f"{s['host']}:{s['port']}")
            cols[2].write(f"From: {s['from_email']}")
            if cols[3].button("Del", key=f"del_smtp_{s['id']}"):
                state['smtps'] = [x for x in state['smtps'] if x['id'] != s['id']]
                save_data(state)
                st.rerun()

with tabs[3]:
    st.header("Email Templates")
    
    with st.expander("Create New Template"):
        t_name = st.text_input("Template Name")
        t_sub = st.text_input("Subject")
        t_body = st.text_area("Body (Plain text or HTML depending on how you send)")
        
        if st.button("Save Template"):
            state['templates'].append({
                'id': str(uuid.uuid4()),
                'name': t_name,
                'subject': t_sub,
                'body': t_body
            })
            save_data(state)
            st.success("Template Saved")
            st.rerun()
            
    st.subheader("Saved Templates")
    for t in state['templates']:
        with st.expander(t['name']):
            st.write(f"**Subject:** {t['subject']}")
            st.write(t['body'])
            if st.button("Delete Template", key=f"del_tpl_{t['id']}"):
                state['templates'] = [x for x in state['templates'] if x['id'] != t['id']]
                save_data(state)
                st.rerun()

with tabs[4]:
    st.header("Campaigns & Scheduler")
    
    with st.expander("Launch New Campaign"):
        c_name = st.text_input("Campaign Name")
        
        list_opts = {f"{l_data['name']} ({len(l_data['emails'])} emails)": k for k, l_data in state['lists'].items()}
        sel_list_name = st.selectbox("Select Leads List", list(list_opts.keys()) if list_opts else ["No lists available"])
        
        tpl_opts = {t['name']: t['id'] for t in state['templates']}
        sel_tpl_name = st.selectbox("Select Template", list(tpl_opts.keys()) if tpl_opts else ["No templates available"])
        
        smtp_opts = {f"{s['user']} ({s['host']})": s['id'] for s in state['smtps']}
        sel_smtp_names = st.multiselect("Select SMTP Accounts (Roulette)", list(smtp_opts.keys()))
        
        schedule_mode = st.checkbox("Schedule for later?")
        sch_date = None
        sch_time = None
        if schedule_mode:
            col1, col2 = st.columns(2)
            sch_date = col1.date_input("Date")
            sch_time = col2.time_input("Time")
            
        if st.button("Start / Schedule Campaign"):
            if not list_opts or not tpl_opts or not sel_smtp_names:
                st.error("Please ensure you have created lists, templates, and added SMTP accounts.")
            else:
                l_id = list_opts[sel_list_name]
                t_id = tpl_opts[sel_tpl_name]
                s_ids = [smtp_opts[n] for n in sel_smtp_names]
                
                c_id = str(uuid.uuid4())
                camp_obj = {
                    'id': c_id,
                    'name': c_name or "Untitled Campaign",
                    'list_id': l_id,
                    'template_id': t_id,
                    'smtp_ids': s_ids,
                    'status': 'Scheduled' if schedule_mode else 'Starting',
                    'sent': 0,
                    'failed': 0,
                    'total': len(state['lists'][l_id]['emails']),
                    'scheduled_time': f"{sch_date} {sch_time}" if schedule_mode else "Immediate",
                    'errors': []
                }
                
                state['campaigns'].append(camp_obj)
                save_data(state)
                
                if schedule_mode:
                    run_date = datetime.datetime.combine(sch_date, sch_time)
                    scheduler.add_job(send_campaign, 'date', run_date=run_date, args=[c_id])
                    st.success(f"Campaign scheduled for {run_date}")
                else:
                    threading.Thread(target=send_campaign, args=(c_id,), daemon=True).start()
                    st.success("Campaign starting in background!")
                    
                time.sleep(1)
                st.rerun()

    st.subheader("Manage Campaigns")
    for c in reversed(state['campaigns']):
        with st.expander(f"{c['name']} - {c['status']}"):
            st.progress(c['sent'] / max(1, c['total']) if c['total'] > 0 else 0)
            cols = st.columns(4)
            cols[0].metric("Sent", c['sent'])
            cols[1].metric("Failed", c['failed'])
            cols[2].metric("Total", c['total'])
            cols[3].metric("Status", c['status'])
            
            if 'errors' in c and len(c['errors']) > 0:
                st.error("Recent Errors logged:")
                for err in c['errors']:
                    st.caption(err)
            
            if cols[3].button("Cancel Campaign", key=f"cancel_camp_{c['id']}"):
                c['status'] = 'Cancelled'
                save_data(state)
                st.rerun()


# Auto Refresh UI so the live counts appear real-time
import streamlit_autorefresh
streamlit_autorefresh.st_autorefresh(interval=3000, limit=None, key="data_refresher")
