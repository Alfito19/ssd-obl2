import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useUI } from '../context/ui'
import { api, ApiError } from '../lib/api'
import type { Cart } from '../lib/types'

export function useCart() {
  const qc = useQueryClient()
  const { toast, setCartOpen } = useUI()
  const cart = useQuery({ queryKey: ['cart'], queryFn: api.cart })

  const onError = (err: Error) =>
    toast({ kind: 'error', message: err instanceof ApiError ? err.message : 'No pudimos actualizar el carrito.' })
  const onSuccess = (data: Cart) => qc.setQueryData(['cart'], data)

  const add = useMutation({
    mutationFn: ({ productId, quantity = 1 }: { productId: string; quantity?: number; name?: string }) =>
      api.addToCart(productId, quantity),
    onSuccess: (data, vars) => {
      onSuccess(data)
      toast({
        kind: 'success',
        message: vars.name ? `${vars.name} se agregó al carrito` : 'Producto agregado al carrito',
        action: { label: 'Ver carrito', onClick: () => setCartOpen(true) },
      })
    },
    onError,
  })

  const setQty = useMutation({
    mutationFn: ({ productId, quantity }: { productId: string; quantity: number }) =>
      api.setCartQty(productId, quantity),
    onSuccess,
    onError,
  })

  const remove = useMutation({
    mutationFn: (productId: string) => api.removeFromCart(productId),
    onSuccess,
    onError,
  })

  return { cart: cart.data, isLoading: cart.isLoading, add, setQty, remove }
}
