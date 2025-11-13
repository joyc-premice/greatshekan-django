from django.shortcuts import render, redirect
from .forms import RegistrationForm
from .models import Account
from django.contrib import messages, auth
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse

# Verification Email
from django.contrib.sites.shortcuts import get_current_site
from django.template.loader import render_to_string
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMessage

from carts.views import _cart_id
from carts.models import Cart, CartItem
import requests


# ====================== REGISTER ======================
def register(request):
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            first_name = form.cleaned_data['first_name']
            last_name = form.cleaned_data['last_name']
            phone_number = form.cleaned_data['phone_number']
            email = form.cleaned_data['email']
            password = form.cleaned_data['password']
            username = email.split("@")[0]
            user = Account.objects.create_user(
                first_name=first_name,
                last_name=last_name,
                email=email,
                username=username,
                password=password
            )
            user.phone_number = phone_number
            user.save()

            # Email de vérification
            current_site = get_current_site(request)
            mail_subject = 'Please activate your account !'
            message = render_to_string('accounts/account_verification_email.html', {
                'user': user,
                'domain': current_site,
                'uid': urlsafe_base64_encode(force_bytes(user.pk)),
                'token': default_token_generator.make_token(user),
            })
            to_email = email
            send_email = EmailMessage(mail_subject, message, to=[to_email])
            send_email.send()
            return redirect('/accounts/login/?command=verification&email=' + email)
    else:
        form = RegistrationForm()
    context = {'form': form}
    return render(request, 'accounts/register.html', context)


# ====================== LOGIN ======================
def login(request):
    if request.method == 'POST':
        email = request.POST['email']
        password = request.POST['password']

        user = auth.authenticate(email=email, password=password)

        if user is not None:
            try:
                # Récupération du panier invité (session)
                cart = Cart.objects.get(cart_id=_cart_id(request))
                cart_items = CartItem.objects.filter(cart=cart)

                if cart_items.exists():
                    # Récupérer les variations des articles de session
                    product_variation_list = []
                    for item in cart_items:
                        variation = list(item.variations.all())
                        product_variation_list.append(variation)

                    # Récupérer les variations des articles déjà liés à l'utilisateur
                    user_cart_items = CartItem.objects.filter(user=user)
                    ex_var_list = []
                    id_list = []
                    for item in user_cart_items:
                        existing_variation = list(item.variations.all())
                        ex_var_list.append(existing_variation)
                        id_list.append(item.id)

                    # Fusion des paniers
                    for pr_variation in product_variation_list:
                        found = False
                        for i, ex_variation in enumerate(ex_var_list):
                            if set(pr_variation) == set(ex_variation):
                                # Même produit avec mêmes variations → incrémenter quantité
                                item_id = id_list[i]
                                item = CartItem.objects.get(id=item_id)
                                session_item = cart_items[product_variation_list.index(pr_variation)]
                                item.quantity += session_item.quantity
                                item.save()
                                found = True
                                break
                        if not found:
                            # Si produit non existant → rattacher à l'utilisateur
                            session_item = cart_items[product_variation_list.index(pr_variation)]
                            session_item.user = user
                            session_item.cart = None
                            session_item.save()

            except Cart.DoesNotExist:
                pass

            # Connexion de l'utilisateur
            auth.login(request, user)
            messages.success(request, 'You are now logged in !')

            # Redirection logique
            url = request.META.get('HTTP_REFERER')
            try:
                query = requests.utils.urlparse(url).query
                params = dict(x.split('=') for x in query.split('&'))
                if 'next' in params:
                    return redirect(params['next'])
            except:
                return redirect('dashboard')

        else:
            messages.error(request, 'Invalid login credentials !')
            return redirect('login')

    return render(request, 'accounts/login.html')


# ====================== LOGOUT ======================
@login_required(login_url='login')
def logout(request):
    auth.logout(request)
    messages.success(request, 'You are logged out !')
    return redirect('login')


# ====================== ACTIVATION ======================
def activate(request, uidb64, token):
    try:
        uid = urlsafe_base64_decode(uidb64).decode()
        user = Account._default_manager.get(pk=uid)
    except(TypeError, ValueError, OverflowError, Account.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        user.is_active = True
        user.save()
        messages.success(request, 'Congratulations! Your account is activated.')
        return redirect('login')
    else:
        messages.error(request, 'Invalid activation link !')
        return redirect('register')


# ====================== DASHBOARD ======================
@login_required(login_url='login')
def dashboard(request):
    return render(request, 'accounts/dashboard.html')


# ====================== PASSWORD RESET ======================
def forgotPassword(request):
    if request.method == 'POST':
        email = request.POST['email']
        if Account.objects.filter(email=email).exists():
            user = Account.objects.get(email__exact=email)

            # Reset password email
            current_site = get_current_site(request)
            mail_subject = 'Reset your password !'
            message = render_to_string('accounts/reset_password_email.html', {
                'user': user,
                'domain': current_site,
                'uid': urlsafe_base64_encode(force_bytes(user.pk)),
                'token': default_token_generator.make_token(user),
            })
            to_email = email
            send_email = EmailMessage(mail_subject, message, to=[to_email])
            send_email.send()

            messages.success(request, 'Password reset email has been sent to your email address.')
            return redirect('login')
        else:
            messages.error(request, 'Account does not exist !')
            return redirect('forgotPassword')
    return render(request, 'accounts/forgotPassword.html')


def resetpassword_validate(request, uidb64, token):
    try:
        uid = urlsafe_base64_decode(uidb64).decode()
        user = Account._default_manager.get(pk=uid)
    except(TypeError, ValueError, OverflowError, Account.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        request.session['uid'] = uid
        messages.success(request, 'Please reset your password !')
        return redirect('resetPassword')
    else:
        messages.error(request, 'This link has been expired !')
        return redirect('login')


def resetPassword(request):
    if request.method == 'POST':
        password = request.POST['password']
        confirm_password = request.POST['confirm_password']

        if password == confirm_password:
            uid = request.session.get('uid')
            user = Account.objects.get(pk=uid)
            user.set_password(password)
            user.save()
            messages.success(request, 'Password reset successfully !')
            return redirect('login')

        else:
            messages.error(request, 'Password do not match !')
            return redirect('resetPassword')

    else:
        return render(request, 'accounts/resetPassword.html')
