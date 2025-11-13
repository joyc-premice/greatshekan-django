from django.shortcuts import render, redirect, get_object_or_404
from store.models import Product, Variation
from .models import Cart, CartItem
from django.core.exceptions import ObjectDoesNotExist
from django.contrib.auth.decorators import login_required

# ------------------------------------------------------------
# UTILITAIRE : récupère ou crée un ID de panier de session
# ------------------------------------------------------------
def _cart_id(request):
    cart = request.session.session_key
    if not cart:
        cart = request.session.create()
    return cart


# ------------------------------------------------------------
# AJOUT D'UN ARTICLE AU PANIER
# ------------------------------------------------------------
def add_cart(request, product_id):
    current_user = request.user
    product = get_object_or_404(Product, id=product_id)

    # 🔹 Récupération des variations (taille, couleur, etc.)
    product_variation = []
    if request.method == 'POST':
        for key, value in request.POST.items():
            try:
                variation = Variation.objects.get(
                    product=product,
                    variation_category__iexact=key,
                    variation_value__iexact=value
                )
                product_variation.append(variation)
            except Variation.DoesNotExist:
                pass

    # ============================================================
    # CAS 1 : UTILISATEUR CONNECTÉ
    # ============================================================
    if current_user.is_authenticated:
        # 🔹 Crée ou récupère un panier lié à la session
        cart, created = Cart.objects.get_or_create(cart_id=_cart_id(request))
        cart.save()

        # 🔹 Vérifie si le produit est déjà dans le panier
        is_cart_item_exists = CartItem.objects.filter(product=product, user=current_user).exists()

        if is_cart_item_exists:
            cart_items = CartItem.objects.filter(product=product, user=current_user)
            for item in cart_items:
                existing_variations = list(item.variations.all())
                if set(existing_variations) == set(product_variation):
                    item.quantity += 1
                    item.cart = cart  # ✅ s’assurer que le lien vers le panier existe
                    item.save()
                    break
            else:
                new_item = CartItem.objects.create(
                    product=product,
                    quantity=1,
                    user=current_user,
                    cart=cart  # ✅ lien explicite avec le panier
                )
                if product_variation:
                    new_item.variations.add(*product_variation)
                new_item.save()
        else:
            cart_item = CartItem.objects.create(
                product=product,
                quantity=1,
                user=current_user,
                cart=cart  # ✅ lien explicite avec le panier
            )
            if product_variation:
                cart_item.variations.add(*product_variation)
            cart_item.save()

        return redirect('cart')

    # ============================================================
    # CAS 2 : UTILISATEUR NON CONNECTÉ
    # ============================================================
    else:
        cart, created = Cart.objects.get_or_create(cart_id=_cart_id(request))
        cart.save()

        is_cart_item_exists = CartItem.objects.filter(product=product, cart=cart).exists()

        if is_cart_item_exists:
            cart_items = CartItem.objects.filter(product=product, cart=cart)
            for item in cart_items:
                existing_variations = list(item.variations.all())
                if set(existing_variations) == set(product_variation):
                    item.quantity += 1
                    item.save()
                    break
            else:
                new_item = CartItem.objects.create(
                    product=product,
                    quantity=1,
                    cart=cart
                )
                if product_variation:
                    new_item.variations.add(*product_variation)
                new_item.save()
        else:
            cart_item = CartItem.objects.create(
                product=product,
                quantity=1,
                cart=cart
            )
            if product_variation:
                cart_item.variations.add(*product_variation)
            cart_item.save()

        return redirect('cart')


# ------------------------------------------------------------
# DIMINUER LA QUANTITÉ OU SUPPRIMER UN ARTICLE
# ------------------------------------------------------------
def remove_cart(request, product_id, cart_item_id):
    product = get_object_or_404(Product, id=product_id)
    try:
        if request.user.is_authenticated:
            cart_item = CartItem.objects.get(product=product, user=request.user, id=cart_item_id)
        else:
            cart = Cart.objects.get(cart_id=_cart_id(request))
            cart_item = CartItem.objects.get(product=product, cart=cart, id=cart_item_id)

        if cart_item.quantity > 1:
            cart_item.quantity -= 1
            cart_item.save()
        else:
            cart_item.delete()
    except CartItem.DoesNotExist:
        pass
    return redirect('cart')


# ------------------------------------------------------------
# SUPPRIMER COMPLÈTEMENT UN ARTICLE DU PANIER
# ------------------------------------------------------------
def remove_cart_item(request, product_id, cart_item_id):
    product = get_object_or_404(Product, id=product_id)
    try:
        if request.user.is_authenticated:
            cart_item = CartItem.objects.get(product=product, user=request.user, id=cart_item_id)
        else:
            cart = Cart.objects.get(cart_id=_cart_id(request))
            cart_item = CartItem.objects.get(product=product, cart=cart, id=cart_item_id)
        cart_item.delete()
    except CartItem.DoesNotExist:
        pass
    return redirect('cart')


# ------------------------------------------------------------
# AFFICHER LE PANIER
# ------------------------------------------------------------
def cart(request, total=0, quantity=0, cart_items=None):
    try:
        tax = 0
        grand_total = 0
        if request.user.is_authenticated:
            cart_items = CartItem.objects.filter(user=request.user, is_active=True)
        else:
            cart = Cart.objects.get(cart_id=_cart_id(request))
            cart_items = CartItem.objects.filter(cart=cart, is_active=True)

        for cart_item in cart_items:
            total += (cart_item.product.price * cart_item.quantity)
            quantity += cart_item.quantity

        tax = (2 * total) / 100
        grand_total = total + tax
    except ObjectDoesNotExist:
        pass

    context = {
        'total': total,
        'quantity': quantity,
        'cart_items': cart_items,
        'tax': tax,
        'grand_total': grand_total,
    }
    return render(request, 'store/cart.html', context)


# ------------------------------------------------------------
# PAGE DE PAIEMENT
# ------------------------------------------------------------
@login_required(login_url='login')
def checkout(request, total=0, quantity=0, cart_items=None):
    try:
        tax = 0
        grand_total = 0
        if request.user.is_authenticated:
            cart_items = CartItem.objects.filter(user=request.user, is_active=True)
        else:
            cart = Cart.objects.get(cart_id=_cart_id(request))
            cart_items = CartItem.objects.filter(cart=cart, is_active=True)

        for cart_item in cart_items:
            total += (cart_item.product.price * cart_item.quantity)
            quantity += cart_item.quantity

        tax = (2 * total) / 100
        grand_total = total + tax
    except ObjectDoesNotExist:
        pass

    context = {
        'total': total,
        'quantity': quantity,
        'cart_items': cart_items,
        'tax': tax,
        'grand_total': grand_total,
    }
    return render(request, 'store/checkout.html', context)
