"""
Exchange Integration Module
Supports Binance and Huobi (HTX) REST APIs for:
- Spot trading (USDC/USDT purchase)
- Deposit address retrieval
- Withdrawal/transfer to external addresses
- Webhook callback verification
- Account balance queries
"""

import base64
import hashlib
import hmac
import logging
import os
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Any
from urllib.parse import urlencode

import httpx
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class ExchangeName(str, Enum):
    BINANCE = "binance"
    HUOBI = "huobi"  # HTX


class OrderSide(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(str, Enum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"


class OrderStatus(str, Enum):
    NEW = "NEW"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELED = "CANCELED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


class TransferStatus(str, Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


@dataclass
class ExchangeConfig:
    name: ExchangeName
    api_key: str
    api_secret: str
    base_url: str
    testnet: bool = False


# ===================== Exception Classes =====================


class ExchangeError(Exception):
    def __init__(
        self, message: str, code: str | None = None, response: dict | None = None
    ):
        super().__init__(message)
        self.code = code
        self.response = response


class BinanceAPIError(ExchangeError):
    """Binance-specific API error."""


class HuobiAPIError(ExchangeError):
    """Huobi-specific API error."""


class InsufficientBalanceError(ExchangeError):
    pass


class InvalidSignatureError(ExchangeError):
    pass


class OrderNotFoundError(ExchangeError):
    pass


# ===================== Request/Response Models =====================


class Balance(BaseModel):
    asset: str
    free: Decimal
    locked: Decimal

    @property
    def total(self) -> Decimal:
        return self.free + self.locked


class TickerPrice(BaseModel):
    symbol: str
    price: Decimal


class OrderRequest(BaseModel):
    symbol: str
    side: OrderSide
    type: OrderType
    quantity: Decimal | None = None
    quoteOrderQty: Decimal | None = None  # For market buy by quote amount
    price: Decimal | None = None
    timeInForce: str | None = "GTC"
    newClientOrderId: str | None = None  # For idempotency


class OrderResponse(BaseModel):
    orderId: int
    clientOrderId: str
    symbol: str
    side: OrderSide
    type: OrderType
    status: OrderStatus
    origQty: Decimal
    executedQty: Decimal
    price: Decimal
    avgPrice: Decimal | None = None
    cummulativeQuoteQty: Decimal
    time: int
    updateTime: int | None = None
    fills: list[dict] = []


class DepositAddress(BaseModel):
    coin: str
    address: str
    tag: str | None = None
    network: str | None = None


class WithdrawalRequest(BaseModel):
    coin: str
    address: str
    amount: Decimal
    network: str | None = None
    tag: str | None = None
    withdrawOrderId: str | None = None  # For idempotency


class WithdrawalResponse(BaseModel):
    id: str
    coin: str
    address: str
    amount: Decimal
    network: str | None = None
    status: TransferStatus
    txId: str | None = None
    fee: Decimal | None = None
    createdAt: int
    updatedAt: int | None = None


class WebhookPayload(BaseModel):
    eventType: str
    eventTime: int
    data: dict[str, Any]


# ===================== Base Exchange Client =====================


class BaseExchangeClient(ABC):
    def __init__(self, config: ExchangeConfig):
        self.config = config
        self.client = httpx.AsyncClient(
            base_url=config.base_url,
            timeout=30.0,
            headers={"Content-Type": "application/json"},
        )

    @abstractmethod
    def _sign_request(self, params: dict, timestamp: int) -> str:
        pass

    @abstractmethod
    def _get_headers(self) -> dict[str, str]:
        pass

    async def _request(
        self,
        method: str,
        endpoint: str,
        params: dict | None = None,
        signed: bool = False,
        **kwargs,
    ) -> dict:
        url = endpoint
        request_params = params or {}

        if signed:
            timestamp = int(time.time() * 1000)
            request_params["timestamp"] = timestamp
            request_params["signature"] = self._sign_request(request_params, timestamp)

        headers = self._get_headers()

        try:
            if method.upper() == "GET":
                response = await self.client.get(
                    url, params=request_params, headers=headers, **kwargs
                )
            elif method.upper() == "POST":
                response = await self.client.post(
                    url, params=request_params, headers=headers, **kwargs
                )
            elif method.upper() == "DELETE":
                response = await self.client.delete(
                    url, params=request_params, headers=headers, **kwargs
                )
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")

            response.raise_for_status()
            data = response.json()

            # Check for API errors
            if isinstance(data, dict) and "code" in data and data["code"] != 200:
                raise ExchangeError(
                    data.get("msg", "Unknown error"),
                    code=str(data.get("code")),
                    response=data,
                )

            return data

        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error: {e.response.status_code} - {e.response.text}")
            raise ExchangeError(
                f"HTTP error: {e.response.status_code}",
                response=e.response.json() if e.response.text else None,
            )
        except httpx.RequestError as e:
            logger.error(f"Request error: {e}")
            raise ExchangeError(f"Network error: {e!s}")

    # ===================== Abstract Methods to Implement =====================

    @abstractmethod
    async def get_balances(self) -> list[Balance]:
        pass

    @abstractmethod
    async def get_ticker_price(self, symbol: str) -> TickerPrice:
        pass

    @abstractmethod
    async def place_order(self, order: OrderRequest) -> OrderResponse:
        pass

    @abstractmethod
    async def get_order(
        self,
        symbol: str,
        order_id: int | None = None,
        client_order_id: str | None = None,
    ) -> OrderResponse:
        pass

    @abstractmethod
    async def cancel_order(
        self,
        symbol: str,
        order_id: int | None = None,
        client_order_id: str | None = None,
    ) -> OrderResponse:
        pass

    @abstractmethod
    async def get_deposit_address(
        self, coin: str, network: str | None = None
    ) -> DepositAddress:
        pass

    @abstractmethod
    async def withdraw(self, withdrawal: WithdrawalRequest) -> WithdrawalResponse:
        pass

    @abstractmethod
    async def get_withdrawal_history(
        self,
        coin: str | None = None,
        start_time: int | None = None,
        end_time: int | None = None,
    ) -> list[WithdrawalResponse]:
        pass

    @abstractmethod
    def verify_webhook_signature(self, payload: bytes, signature: str) -> bool:
        pass

    async def close(self):
        await self.client.aclose()


# ===================== Binance Client =====================


class BinanceClient(BaseExchangeClient):
    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
        config: ExchangeConfig = None,
        **kwargs,
    ):
        # Support both direct parameters and config object
        if config is None:
            config = ExchangeConfig(
                name=ExchangeName.BINANCE,
                api_key=api_key or kwargs.get("api_key", ""),
                api_secret=api_secret or kwargs.get("api_secret", ""),
                base_url=kwargs.get("base_url", "https://api.binance.com"),
                testnet=kwargs.get("testnet", False),
            )
        elif api_key and api_secret:
            # Override config with provided params
            config.api_key = api_key
            config.api_secret = api_secret

        if config.testnet:
            config.base_url = "https://testnet.binance.vision"
        super().__init__(config)

    def _sign_request(self, params: dict, timestamp: int) -> str:
        query_string = urlencode(sorted(params.items()))
        signature = hmac.new(
            self.config.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return signature

    def _generate_signature(self, params: dict) -> str:
        """Generate signature for given params (test compatibility)."""
        return self._sign_request(params, int(time.time() * 1000))

    def _build_signed_params(self, params: dict) -> dict:
        """Build signed params with timestamp and signature (test compatibility)."""
        timestamp = int(time.time() * 1000)
        signed_params = params.copy()
        signed_params["timestamp"] = timestamp
        signed_params["signature"] = self._sign_request(signed_params, timestamp)
        return signed_params

    def _get_headers(self) -> dict[str, str]:
        return {"X-MBX-APIKEY": self.config.api_key}

    async def get_balances(self) -> list[Balance]:
        data = await self._request("GET", "/api/v3/account", signed=True)
        balances = []
        for b in data.get("balances", []):
            free = Decimal(b["free"])
            locked = Decimal(b["locked"])
            if free > 0 or locked > 0:
                balances.append(Balance(asset=b["asset"], free=free, locked=locked))
        return balances

    async def get_ticker_price(self, symbol: str) -> TickerPrice:
        data = await self._request(
            "GET", "/api/v3/ticker/price", params={"symbol": symbol}
        )
        return TickerPrice(symbol=data["symbol"], price=Decimal(data["price"]))

    async def place_order(self, order: OrderRequest) -> OrderResponse:
        params = {
            "symbol": order.symbol,
            "side": order.side.value,
            "type": order.type.value,
        }
        if order.quantity:
            params["quantity"] = str(order.quantity)
        if order.quoteOrderQty:
            params["quoteOrderQty"] = str(order.quoteOrderQty)
        if order.price:
            params["price"] = str(order.price)
        if order.timeInForce:
            params["timeInForce"] = order.timeInForce
        if order.newClientOrderId:
            params["newClientOrderId"] = order.newClientOrderId

        data = await self._request("POST", "/api/v3/order", params=params, signed=True)
        return self._parse_order_response(data)

    async def get_order(
        self,
        symbol: str,
        order_id: int | None = None,
        client_order_id: str | None = None,
    ) -> OrderResponse:
        params = {"symbol": symbol}
        if order_id:
            params["orderId"] = order_id
        if client_order_id:
            params["origClientOrderId"] = client_order_id
        data = await self._request("GET", "/api/v3/order", params=params, signed=True)
        return self._parse_order_response(data)

    async def cancel_order(
        self,
        symbol: str,
        order_id: int | None = None,
        client_order_id: str | None = None,
    ) -> OrderResponse:
        params = {"symbol": symbol}
        if order_id:
            params["orderId"] = order_id
        if client_order_id:
            params["origClientOrderId"] = client_order_id
        data = await self._request(
            "DELETE", "/api/v3/order", params=params, signed=True
        )
        return self._parse_order_response(data)

    async def get_deposit_address(
        self, coin: str, network: str | None = None
    ) -> DepositAddress:
        params = {"coin": coin}
        if network:
            params["network"] = network
        data = await self._request(
            "GET", "/sapi/v1/capital/deposit/address", params=params, signed=True
        )
        return DepositAddress(
            coin=data["coin"],
            address=data["address"],
            tag=data.get("addressTag"),
            network=data.get("network"),
        )

    async def withdraw(self, withdrawal: WithdrawalRequest) -> WithdrawalResponse:
        params = {
            "coin": withdrawal.coin,
            "address": withdrawal.address,
            "amount": str(withdrawal.amount),
        }
        if withdrawal.network:
            params["network"] = withdrawal.network
        if withdrawal.tag:
            params["addressTag"] = withdrawal.tag
        if withdrawal.withdrawOrderId:
            params["withdrawOrderId"] = withdrawal.withdrawOrderId

        data = await self._request(
            "POST", "/sapi/v1/capital/withdraw/apply", params=params, signed=True
        )
        return WithdrawalResponse(
            id=str(data["id"]),
            coin=withdrawal.coin,
            address=withdrawal.address,
            amount=withdrawal.amount,
            network=withdrawal.network,
            status=TransferStatus.PENDING,
            createdAt=int(time.time() * 1000),
        )

    async def get_withdrawal_history(
        self,
        coin: str | None = None,
        start_time: int | None = None,
        end_time: int | None = None,
    ) -> list[WithdrawalResponse]:
        params = {}
        if coin:
            params["coin"] = coin
        if start_time:
            params["startTime"] = start_time
        if end_time:
            params["endTime"] = end_time
        data = await self._request(
            "GET", "/sapi/v1/capital/withdraw/history", params=params, signed=True
        )
        return [
            WithdrawalResponse(
                id=str(w["id"]),
                coin=w["coin"],
                address=w["address"],
                amount=Decimal(w["amount"]),
                network=w.get("network"),
                status=self._map_withdrawal_status(w["status"]),
                txId=w.get("txId"),
                fee=Decimal(w["fee"]) if w.get("fee") else None,
                createdAt=w["applyTime"],
                updatedAt=w.get("completeTime"),
            )
            for w in data
        ]

    def verify_webhook_signature(self, payload: bytes, signature: str) -> bool:
        # Binance uses HMAC-SHA256 with API secret
        expected = hmac.new(
            self.config.api_secret.encode("utf-8"), payload, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    def _parse_order_response(self, data: dict) -> OrderResponse:
        return OrderResponse(
            orderId=data["orderId"],
            clientOrderId=data["clientOrderId"],
            symbol=data["symbol"],
            side=OrderSide(data["side"]),
            type=OrderType(data["type"]),
            status=OrderStatus(data["status"]),
            origQty=Decimal(data["origQty"]),
            executedQty=Decimal(data["executedQty"]),
            price=Decimal(data["price"]),
            avgPrice=Decimal(data["avgPrice"]) if data.get("avgPrice") else None,
            cummulativeQuoteQty=Decimal(data["cummulativeQuoteQty"]),
            time=data["time"],
            updateTime=data.get("updateTime"),
            fills=data.get("fills", []),
        )

    def _map_withdrawal_status(self, status: str) -> TransferStatus:
        mapping = {
            "0": TransferStatus.PENDING,
            "1": TransferStatus.PROCESSING,
            "2": TransferStatus.COMPLETED,
            "3": TransferStatus.FAILED,
            "4": TransferStatus.FAILED,
            "5": TransferStatus.FAILED,
        }
        return mapping.get(status, TransferStatus.PENDING)


# ===================== Huobi (HTX) Client =====================


class HuobiClient(BaseExchangeClient):
    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
        config: ExchangeConfig = None,
        **kwargs,
    ):
        # Support both direct parameters and config object
        if config is None:
            config = ExchangeConfig(
                name=ExchangeName.HUOBI,
                api_key=api_key or kwargs.get("api_key", ""),
                api_secret=api_secret or kwargs.get("api_secret", ""),
                base_url=kwargs.get("base_url", "https://api.huobi.pro"),
                testnet=kwargs.get("testnet", False),
            )
        elif api_key and api_secret:
            # Override config with provided params
            config.api_key = api_key
            config.api_secret = api_secret

        if config.testnet:
            config.base_url = "https://api-testnet.huobi.pro"
        else:
            config.base_url = "https://api.huobi.pro"
        super().__init__(config)

    def _sign_request(self, params: dict, timestamp: int) -> str:
        params["AccessKeyId"] = self.config.api_key
        params["SignatureMethod"] = "HmacSHA256"
        params["SignatureVersion"] = "2"
        params["Timestamp"] = time.strftime(
            "%Y-%m-%dT%H:%M:%S", time.gmtime(timestamp / 1000)
        )

        # Sort parameters
        sorted_params = sorted(params.items())
        query_string = urlencode(sorted_params)

        payload = f"GET\napi.huobi.pro\n/v1/account/accounts\n{query_string}"
        signature = hmac.new(
            self.config.api_secret.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        return base64.b64encode(signature).decode("utf-8")

    def _generate_signature(
        self, params: dict, method: str = "GET", path: str = "/v1/order/orders/place"
    ) -> str:
        """Generate signature for given params (test compatibility)."""
        params["AccessKeyId"] = self.config.api_key
        params["SignatureMethod"] = "HmacSHA256"
        params["SignatureVersion"] = "2"
        params["Timestamp"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())

        sorted_params = sorted(params.items())
        query_string = urlencode(sorted_params)

        host = "api.huobi.pro"
        payload = f"{method}\n{host}\n{path}\n{query_string}"
        signature = hmac.new(
            self.config.api_secret.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        return base64.b64encode(signature).decode("utf-8")

    def _get_headers(self) -> dict[str, str]:
        return {"Content-Type": "application/json"}

    async def get_balances(self) -> list[Balance]:
        # Huobi requires getting account ID first
        accounts = await self._request("GET", "/v1/account/accounts")
        spot_account = next(
            (a for a in accounts.get("data", []) if a["type"] == "spot"), None
        )
        if not spot_account:
            return []

        account_id = spot_account["id"]
        data = await self._request(
            "GET", f"/v1/account/accounts/{account_id}/balance", signed=True
        )

        balances = []
        for b in data.get("data", {}).get("list", []):
            if b["type"] == "trade" or b["type"] == "frozen":
                Decimal(b["balance"])
            else:
                continue
            # Note: Huobi returns separate entries for trade/frozen
        return balances

    async def get_ticker_price(self, symbol: str) -> TickerPrice:
        # Huobi uses lowercase symbols like "btcusdt"
        hb_symbol = symbol.lower()
        data = await self._request(
            "GET", "/market/detail/merged", params={"symbol": hb_symbol}
        )
        tick = data.get("tick", {})
        return TickerPrice(symbol=symbol, price=Decimal(str(tick.get("close", 0))))

    async def place_order(self, order: OrderRequest) -> OrderResponse:
        # Huobi order placement
        hb_symbol = order.symbol.lower()
        params = {
            "account-id": await self._get_spot_account_id(),
            "symbol": hb_symbol,
            "type": self._map_order_type(order),
            "amount": str(order.quantity)
            if order.quantity
            else str(order.quoteOrderQty),
            "source": "spot-api",
        }
        if order.price and order.type == OrderType.LIMIT:
            params["price"] = str(order.price)
        if order.newClientOrderId:
            params["client-order-id"] = order.newClientOrderId

        data = await self._request(
            "POST", "/v1/order/orders/place", params=params, signed=True
        )
        order_id = data.get("data")
        if not order_id:
            raise ExchangeError("Failed to place order", response=data)
        return await self.get_order(order.symbol, order_id=order_id)

    async def get_order(
        self,
        symbol: str,
        order_id: int | None = None,
        client_order_id: str | None = None,
    ) -> OrderResponse:
        if order_id:
            data = await self._request(
                "GET", f"/v1/order/orders/{order_id}", signed=True
            )
        elif client_order_id:
            data = await self._request(
                "GET",
                "/v1/order/orders/getClientOrder",
                params={"clientOrderId": client_order_id},
                signed=True,
            )
        else:
            raise ValueError("Either order_id or client_order_id required")
        return self._parse_huobi_order(data.get("data", {}))

    async def cancel_order(
        self,
        symbol: str,
        order_id: int | None = None,
        client_order_id: str | None = None,
    ) -> OrderResponse:
        if order_id:
            await self._request(
                "POST", f"/v1/order/orders/{order_id}/submitcancel", signed=True
            )
        else:
            raise ValueError("order_id required for Huobi cancel")
        # Return updated order
        return await self.get_order(symbol, order_id=order_id)

    async def get_deposit_address(
        self, coin: str, network: str | None = None
    ) -> DepositAddress:
        params = {"currency": coin.lower()}
        if network:
            params["chain"] = network
        data = await self._request(
            "GET", "/v2/account/deposit/address", params=params, signed=True
        )
        addr_data = data.get("data", [{}])[0]
        return DepositAddress(
            coin=coin,
            address=addr_data.get("address", ""),
            tag=addr_data.get("addressTag"),
            network=network,
        )

    async def withdraw(self, withdrawal: WithdrawalRequest) -> WithdrawalResponse:
        params = {
            "address": withdrawal.address,
            "amount": str(withdrawal.amount),
            "currency": withdrawal.coin.lower(),
        }
        if withdrawal.network:
            params["chain"] = withdrawal.network
        if withdrawal.tag:
            params["addr-tag"] = withdrawal.tag
        if withdrawal.withdrawOrderId:
            params["client-order-id"] = withdrawal.withdrawOrderId

        data = await self._request(
            "POST", "/v1/dw/withdraw/api/create", params=params, signed=True
        )
        withdraw_id = data.get("data")
        return WithdrawalResponse(
            id=str(withdraw_id),
            coin=withdrawal.coin,
            address=withdrawal.address,
            amount=withdrawal.amount,
            network=withdrawal.network,
            status=TransferStatus.PENDING,
            createdAt=int(time.time() * 1000),
        )

    async def get_withdrawal_history(
        self,
        coin: str | None = None,
        start_time: int | None = None,
        end_time: int | None = None,
    ) -> list[WithdrawalResponse]:
        params = {}
        if coin:
            params["currency"] = coin.lower()
        if start_time:
            params["start-time"] = start_time
        if end_time:
            params["end-time"] = end_time
        data = await self._request(
            "GET", "/v1/dw/withdraw/query", params=params, signed=True
        )
        return [
            WithdrawalResponse(
                id=str(w["id"]),
                coin=w["currency"].upper(),
                address=w["address"],
                amount=Decimal(str(w["amount"])),
                network=w.get("chain"),
                status=self._map_huobi_withdrawal_status(w["state"]),
                txId=w.get("tx-hash"),
                fee=Decimal(str(w["fee"])) if w.get("fee") else None,
                createdAt=w["created-at"],
                updatedAt=w.get("updated-at"),
            )
            for w in data.get("data", [])
        ]

    def verify_webhook_signature(self, payload: bytes, signature: str) -> bool:
        # Huobi webhook verification (if supported)
        # Typically uses HMAC-SHA256 with a separate webhook secret
        return False  # Implement based on Huobi's webhook docs

    async def _get_spot_account_id(self) -> int:
        accounts = await self._request("GET", "/v1/account/accounts")
        spot = next((a for a in accounts.get("data", []) if a["type"] == "spot"), None)
        if not spot:
            raise ExchangeError("No spot account found")
        return spot["id"]

    def _map_order_type(self, order: OrderRequest) -> str:
        mapping = {
            (OrderSide.BUY, OrderType.MARKET): "buy-market",
            (OrderSide.SELL, OrderType.MARKET): "sell-market",
            (OrderSide.BUY, OrderType.LIMIT): "buy-limit",
            (OrderSide.SELL, OrderType.LIMIT): "sell-limit",
        }
        return mapping.get((order.side, order.type), "buy-market")

    def _parse_huobi_order(self, data: dict) -> OrderResponse:
        side = OrderSide.BUY if "buy" in data.get("type", "") else OrderSide.SELL
        return OrderResponse(
            orderId=data.get("id", 0),
            clientOrderId=data.get("client-order-id", ""),
            symbol=data.get("symbol", "").upper(),
            side=side,
            type=OrderType.MARKET
            if "market" in data.get("type", "")
            else OrderType.LIMIT,
            status=self._map_huobi_order_status(data.get("state", "")),
            origQty=Decimal(str(data.get("amount", 0))),
            executedQty=Decimal(str(data.get("field-amount", 0))),
            price=Decimal(str(data.get("price", 0))),
            avgPrice=Decimal(str(data.get("price", 0)))
            if data.get("field-amount")
            else None,
            cummulativeQuoteQty=Decimal(str(data.get("field-cash-amount", 0))),
            time=data.get("created-at", 0),
            updateTime=data.get("updated-at"),
            fills=[],
        )

    def _map_huobi_order_status(self, state: str) -> OrderStatus:
        mapping = {
            "pre-submitted": OrderStatus.NEW,
            "submitted": OrderStatus.NEW,
            "partial-filled": OrderStatus.PARTIALLY_FILLED,
            "partial-canceled": OrderStatus.CANCELED,
            "filled": OrderStatus.FILLED,
            "canceled": OrderStatus.CANCELED,
        }
        return mapping.get(state, OrderStatus.NEW)

    def _map_huobi_withdrawal_status(self, state: str) -> TransferStatus:
        mapping = {
            "pending": TransferStatus.PENDING,
            "processing": TransferStatus.PROCESSING,
            "confirmed": TransferStatus.COMPLETED,
            "failed": TransferStatus.FAILED,
            "cancelled": TransferStatus.FAILED,
        }
        return mapping.get(state, TransferStatus.PENDING)


# ===================== Exchange Factory =====================


class ExchangeFactory:
    _clients: dict[ExchangeName, BaseExchangeClient] = {}

    @classmethod
    def create_client(cls, config: ExchangeConfig) -> BaseExchangeClient:
        if config.name == ExchangeName.BINANCE:
            return BinanceClient(config=config)
        elif config.name == ExchangeName.HUOBI:
            return HuobiClient(config=config)
        else:
            raise ValueError(f"Unsupported exchange: {config.name}")

    @classmethod
    def get_client(cls, name: ExchangeName) -> BaseExchangeClient | None:
        return cls._clients.get(name)

    @classmethod
    def register_client(cls, name: ExchangeName, client: BaseExchangeClient):
        cls._clients[name] = client

    @classmethod
    async def close_all(cls):
        for client in cls._clients.values():
            await client.close()
        cls._clients.clear()


# ===================== Configuration Helper =====================


def load_exchange_configs() -> dict[ExchangeName, ExchangeConfig]:
    """Load exchange configurations from environment variables."""
    configs = {}

    # Binance
    binance_key = os.getenv("BINANCE_API_KEY")
    binance_secret = os.getenv("BINANCE_API_SECRET")
    if binance_key and binance_secret:
        configs[ExchangeName.BINANCE] = ExchangeConfig(
            name=ExchangeName.BINANCE,
            api_key=binance_key,
            api_secret=binance_secret,
            base_url=os.getenv("BINANCE_BASE_URL", "https://api.binance.com"),
            testnet=os.getenv("BINANCE_TESTNET", "false").lower() == "true",
        )

    # Huobi
    huobi_key = os.getenv("HUOBI_API_KEY")
    huobi_secret = os.getenv("HUOBI_API_SECRET")
    if huobi_key and huobi_secret:
        configs[ExchangeName.HUOBI] = ExchangeConfig(
            name=ExchangeName.HUOBI,
            api_key=huobi_key,
            api_secret=huobi_secret,
            base_url=os.getenv("HUOBI_BASE_URL", "https://api.huobi.pro"),
            testnet=os.getenv("HUOBI_TESTNET", "false").lower() == "true",
        )

    return configs


# ===================== High-Level Service =====================


class ExchangeService:
    """High-level service for exchange operations with retry logic and idempotency."""

    def __init__(self, default_exchange: ExchangeName = ExchangeName.BINANCE):
        self.default_exchange = default_exchange
        self.clients: dict[ExchangeName, BaseExchangeClient] = {}

    async def initialize(self):
        configs = load_exchange_configs()
        for name, config in configs.items():
            self.clients[name] = ExchangeFactory.create_client(config)
        logger.info(f"Initialized {len(self.clients)} exchange clients")

    def _get_client(self, exchange: ExchangeName | None = None) -> BaseExchangeClient:
        name = exchange or self.default_exchange
        if name not in self.clients:
            raise ExchangeError(f"Exchange client not initialized: {name}")
        return self.clients[name]

    # --- Idempotent Order Placement ---
    async def place_order_idempotent(
        self,
        symbol: str,
        side: OrderSide,
        order_type: OrderType,
        quantity: Decimal | None = None,
        quote_qty: Decimal | None = None,
        price: Decimal | None = None,
        client_order_id: str | None = None,
        exchange: ExchangeName | None = None,
        max_retries: int = 3,
    ) -> OrderResponse:
        """
        Place an order with idempotency key (client_order_id).
        Retries on transient failures.
        """
        if not client_order_id:
            import uuid

            client_order_id = f"ylpay-{uuid.uuid4().hex[:16]}"

        order = OrderRequest(
            symbol=symbol,
            side=side,
            type=order_type,
            quantity=quantity,
            quoteOrderQty=quote_qty,
            price=price,
            newClientOrderId=client_order_id,
        )

        client = self._get_client(exchange)
        last_error = None

        for attempt in range(max_retries):
            try:
                response = await client.place_order(order)
                # Check if order was already placed (idempotent success)
                if response.status in (
                    OrderStatus.FILLED,
                    OrderStatus.PARTIALLY_FILLED,
                    OrderStatus.NEW,
                ):
                    return response
                # If rejected or expired, don't retry
                if response.status in (OrderStatus.REJECTED, OrderStatus.EXPIRED):
                    return response
            except ExchangeError as e:
                last_error = e
                # Retry on transient errors
                if e.code in (
                    "-1001",
                    "-1002",
                    "-1003",
                    "-1021",
                ):  # Binance transient codes
                    await asyncio.sleep(2**attempt)  # Exponential backoff
                    continue
                # Check if order already exists (idempotent)
                if "duplicate" in str(e).lower() or "already exists" in str(e).lower():
                    # Try to fetch existing order
                    try:
                        return await client.get_order(
                            symbol, client_order_id=client_order_id
                        )
                    except Exception:
                        pass
                raise

        raise ExchangeError(
            f"Order placement failed after {max_retries} retries: {last_error}"
        )

    # --- Idempotent Withdrawal ---
    async def withdraw_idempotent(
        self,
        coin: str,
        address: str,
        amount: Decimal,
        network: str | None = None,
        tag: str | None = None,
        withdraw_order_id: str | None = None,
        exchange: ExchangeName | None = None,
        max_retries: int = 3,
    ) -> WithdrawalResponse:
        """Withdraw with idempotency key."""
        if not withdraw_order_id:
            import uuid

            withdraw_order_id = f"ylpay-withdraw-{uuid.uuid4().hex[:16]}"

        withdrawal = WithdrawalRequest(
            coin=coin,
            address=address,
            amount=amount,
            network=network,
            tag=tag,
            withdrawOrderId=withdraw_order_id,
        )

        client = self._get_client(exchange)
        last_error = None

        for attempt in range(max_retries):
            try:
                return await client.withdraw(withdrawal)
            except ExchangeError as e:
                last_error = e
                if "duplicate" in str(e).lower() or "already exists" in str(e).lower():
                    # Try to fetch existing withdrawal
                    history = await client.get_withdrawal_history(coin=coin)
                    for w in history:
                        if w.id == withdraw_order_id or (
                            w.txId and w.txId == withdraw_order_id
                        ):
                            return w
                if attempt < max_retries - 1:
                    await asyncio.sleep(2**attempt)
                    continue
                raise

        raise ExchangeError(
            f"Withdrawal failed after {max_retries} retries: {last_error}"
        )

    # --- Auto Transfer: Purchase Crypto and Transfer to External Address ---
    async def purchase_and_transfer(
        self,
        symbol: str,  # e.g., "USDCUSDT" or "USDTUSDC"
        quote_qty: Decimal,  # Amount in quote currency (USDT)
        target_address: str,
        target_network: str,
        exchange: ExchangeName | None = None,
        client_order_id: str | None = None,
        withdraw_order_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Complete flow: Market buy -> Wait for fill -> Withdraw to external address.
        Returns combined result with order and withdrawal details.
        """
        client = self._get_client(exchange)

        # Step 1: Place market buy order
        base_coin = symbol.replace("USDT", "").replace("USDC", "")
        order = await self.place_order_idempotent(
            symbol=symbol,
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quote_qty=quote_qty,
            client_order_id=client_order_id,
            exchange=exchange,
        )

        if order.status != OrderStatus.FILLED:
            # Wait for fill (poll)
            for _ in range(30):  # Max 30 seconds
                await asyncio.sleep(1)
                order = await client.get_order(symbol, client_order_id=client_order_id)
                if order.status == OrderStatus.FILLED:
                    break

        if order.status != OrderStatus.FILLED:
            raise ExchangeError(f"Order not filled: {order.status}")

        # Step 2: Get the received amount (base currency)
        received_amount = order.executedQty

        # Step 3: Withdraw to external address
        withdrawal = await self.withdraw_idempotent(
            coin=base_coin,
            address=target_address,
            amount=received_amount,
            network=target_network,
            withdraw_order_id=withdraw_order_id,
            exchange=exchange,
        )

        return {
            "order": order,
            "withdrawal": withdrawal,
            "received_amount": str(received_amount),
            "status": "completed",
        }

    async def close(self):
        for client in self.clients.values():
            await client.close()


# Import asyncio at the end to avoid circular imports
import asyncio
