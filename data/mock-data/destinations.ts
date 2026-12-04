import type { Destination } from '@/types'
const u = (id: string) => `https://images.unsplash.com/${id}?auto=format&fit=crop&w=900&q=70`
export const destinations: Destination[] = [
  { id: 'goa', name: 'Goa', country: 'India', category: 'Beaches', rating: 4.7, budget: 18000, popularity: 98, desc: 'Sunny beaches, Portuguese forts and a lively food and nightlife scene.', img: u('photo-1512343879784-a960bf40e7f2') },
  { id: 'manali', name: 'Manali', country: 'India', category: 'Mountains', rating: 4.6, budget: 22000, popularity: 91, desc: 'Snowy passes, Beas river camps and Himalayan adventure sports.', img: u('photo-1626621341517-bbf3d9990a23') },
  { id: 'kerala', name: 'Kerala', country: 'India', category: 'Nature', rating: 4.8, budget: 26000, popularity: 93, desc: 'Backwater houseboats, tea hills in Munnar and Ayurvedic retreats.', img: u('photo-1602216056096-3b40cc0c9944') },
  { id: 'bali', name: 'Bali', country: 'Indonesia', category: 'Beaches', rating: 4.8, budget: 65000, popularity: 96, desc: 'Rice terraces, surf beaches and temples set in tropical jungle.', img: u('photo-1537996194471-e657df975ab4') },
  { id: 'tokyo', name: 'Tokyo', country: 'Japan', category: 'Cities', rating: 4.9, budget: 120000, popularity: 95, desc: 'Neon districts, sushi counters, quiet shrines and superb transit.', img: u('photo-1540959733332-eab4deabeeaf') },
  { id: 'switzerland', name: 'Switzerland', country: 'Switzerland', category: 'Mountains', rating: 4.9, budget: 180000, popularity: 90, desc: 'Alpine trains, lakeside towns and some of the best hiking in Europe.', img: u('photo-1530122037265-a5f1f91d3b99') },
]
