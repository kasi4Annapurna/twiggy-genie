from typing_extensions import TypedDict
class Dish(TypedDict):
    dish_id: str; dish: str; price: float; spice: int; restaurant_id: str; restaurant: str; rating: float; eta_min: int
class Line(Dish): qty: int
class Search(TypedDict): results: list[Dish]
class Menu(TypedDict): dishes: list[Dish]
class Cart(TypedDict): items: list[Line]; total: float
class Preview(Cart):
    confirmation_id: str; address: str | None; over_budget: bool; needs_high_value_confirmation: bool
class Order(TypedDict): order_id: str; status: str; total: float
