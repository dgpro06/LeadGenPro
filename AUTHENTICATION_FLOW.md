# Authentication System Integration Flow

## 🔐 Complete Login System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     USER INTERACTION                        │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
        ┌─────────────────────────────────────────┐
        │     Landing Page (home.html)           │
        │  - "Sign In" button in navigation      │
        │  - "Sign Up" button in navigation      │
        └─────────────────────────────────────────┘
                              │
                              ▼
        ┌─────────────────────────────────────────┐
        │  /login/ URL (urls.py line 27)         │
        └─────────────────────────────────────────┘
                              │
                              ▼
        ┌─────────────────────────────────────────┐
        │   Login Form (auth/login.html)         │
        │   <form method="POST" action="/login/">│
        │   - Username/Email input               │
        │   - Password input                     │
        │   - CSRF token                         │
        └─────────────────────────────────────────┘
                              │
                              ▼ [POST Request]
        ┌─────────────────────────────────────────┐
        │  CustomLoginView (views.py line 12-19) │
        │  - template_name = 'auth/login.html'   │
        │  - Uses Django's LoginView class       │
        │  - Validates credentials              │
        └─────────────────────────────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │ Is Valid User?  │
                    └─────────────────┘
                              │
                    ┌─────────┴─────────┐
                    │                   │
            ┌───────▼──────┐      ┌─────▼──────┐
            │    YES        │      │    NO      │
            │  (Success)    │      │ (Failure)  │
            └───────┬───────┘      └─────┬──────┘
                    │                   │
                    │                   ▼
                    │        ┌──────────────────────┐
                    │        │ Show Error Message   │
                    │        │ Stay on login page   │
                    │        └──────────────────────┘
                    │
                    ▼
        ┌─────────────────────────────────────────┐
        │     Redirect to Dashboard              │
        │     (LOGIN_REDIRECT_URL setting)      │
        └─────────────────────────────────────────┘
                              │
                              ▼
        ┌─────────────────────────────────────────┐
        │  Dashboard (/dashboard/)               │
        │  - @login_required decorator            │
        │  - Protected route                     │
        │  - Shows user stats                    │
        │  - Link to submit ICP                 │
        └─────────────────────────────────────────┘
```

## 📍 Key Integration Points

### 1. **URL Configuration** (`LeadGen/urls.py`)
```python
path('login/', views.CustomLoginView.as_view(), name='login'),
```
- Maps `/login/` URL to the login view
- Named 'login' for template URL references

### 2. **Backend View** (`LeadGen/views.py`)
```python
class CustomLoginView(LoginView):
    template_name = 'auth/login.html'
    redirect_authenticated_user = True
```
- Inherits from Django's `LoginView`
- Specifies which template to render
- Handles authentication logic automatically

### 3. **Frontend Form** (`templates/auth/login.html`)
```html
<form method="POST" action="{% url 'login' %}">
    {% csrf_token %}
    <input name="username" required>
    <input name="password" type="password" required>
    <button type="submit">Sign in</button>
</form>
```
- Form submits to `/login/`
- Includes CSRF protection
- Required fields for validation

### 4. **Settings Configuration** (`LeadGen/settings.py`)
```python
LOGIN_URL = '/login/'              # Redirect here if not authenticated
LOGIN_REDIRECT_URL = '/dashboard/' # Where to go after login
LOGOUT_REDIRECT_URL = '/'          # Where to go after logout
```

### 5. **Authentication Middleware**
```python
'django.contrib.auth.middleware.AuthenticationMiddleware'
```
- Tracks user authentication state
- Enables `request.user` in views
- Automatically redirects unauthenticated users

## 🔄 Complete User Journey

1. **User clicks "Sign In"** on landing page
2. **Navigates to** `/login/` 
3. **Sees login form** (`auth/login.html`)
4. **Submits credentials** via POST request
5. **Django validates** using `CustomLoginView`
6. **If valid:** Redirects to `/dashboard/`
7. **If invalid:** Shows error message, stays on login page
8. **Dashboard shows** user-specific content

## 🔗 All Authentication URLs

| URL | View | Template | Purpose |
|-----|------|---------|---------|
| `/login/` | `CustomLoginView` | `auth/login.html` | Sign in |
| `/register/` | `signup` | `auth/register.html` | Sign up |
| `/logout/` | `LogoutView` | - | Sign out |
| `/dashboard/` | `dashboard` | `dashboard.html` | Protected dashboard |
| `/submit-icp/` | `submit_icp` | `submit_icp.html` | Submit ICP |
| `/password-reset/` | `CustomPasswordResetView` | `auth/password_reset.html` | Reset password |

## 🛡️ Protected Routes

Routes marked with `@login_required` decorator:
- `/dashboard/` - Line 43 in views.py
- `/submit-icp/` - Line 48 in views.py

If user tries to access these without being logged in, Django automatically redirects to `/login/`.

